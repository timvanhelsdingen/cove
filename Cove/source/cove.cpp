#include <KOverlayIconPlugin>
#include <KDirNotify>
#include <QCache>
#include <QFile>
#include <QFutureWatcher>
#include <QThreadPool>
#include <QtConcurrentRun>
#include <QUrl>
#include <QSet>
#include <QStandardPaths>
#include <QElapsedTimer>
#include <sys/xattr.h>
#include <sys/inotify.h>
#include <unistd.h>
#include <QSocketNotifier>
#include <QDir>
#include <QFileInfo>
#include <QTimer>
#include <QHash>

struct Badge { QStringList icons; qint64 updated; };
class Cove final : public KOverlayIconPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID "org.kde.overlayicon.covetrial")
    QCache<QUrl,Badge> cache{12000};
    QSet<QUrl> busy, dirty;
    // Dolphin's Assign Tags updates xattrs without necessarily sending
    // KDirNotify. One directory watch covers every visible child.
    int events = -1;
    QHash<int,QString> paths;
    QHash<QString,int> watches;
    QList<int> recent;
    QSet<QUrl> pending;
    QTimer settle;
    void monitor(const QUrl &url) {
        if(events<0) return;
        const auto parent=QFileInfo(url.toLocalFile()).absolutePath();
        int id=watches.value(parent,-1);
        if(id<0) {
            id=inotify_add_watch(events,QFile::encodeName(parent).constData(),
                                 IN_ONLYDIR|IN_ATTRIB|IN_MOVED_TO|IN_DELETE_SELF|IN_MOVE_SELF);
            if(id<0)return;
            if(paths.contains(id))watches.remove(paths.value(id));
            watches.insert(parent,id);paths.insert(id,parent);
        }
        if(!recent.isEmpty() && recent.last()==id)return;
        recent.removeOne(id);recent.append(id);
        if(recent.size()>96){
            const auto old=recent.takeFirst();
            watches.remove(paths.take(old));inotify_rm_watch(events,old);
        }
    }
    void drain() {
        alignas(inotify_event) char buf[16384];
        for(ssize_t bytes;(bytes=::read(events,buf,sizeof buf))>0;){
            for(ssize_t pos=0;pos<bytes;){
                const auto *ev=reinterpret_cast<const inotify_event*>(buf+pos);
                pos+=sizeof(inotify_event)+ev->len;
                if(!paths.contains(ev->wd))continue;
                if(ev->mask & (IN_IGNORED|IN_MOVE_SELF|IN_DELETE_SELF)){
                    watches.remove(paths.take(ev->wd));recent.removeOne(ev->wd);
                    if(ev->mask & IN_MOVE_SELF)inotify_rm_watch(events,ev->wd);
                    continue;
                }
                if(!ev->len)continue;
                auto url=QUrl::fromLocalFile(QDir(paths.value(ev->wd)).filePath(QFile::decodeName(ev->name)));
                if(cache.contains(url)||busy.contains(url))pending.insert(url);
            }
        }
        if(!pending.isEmpty()&&!settle.isActive())settle.start(60);
    }
    QElapsedTimer clock;
    QThreadPool pool;
    const QString dir = QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation)+"/cove-kde/badges/";
    static QString readTag(const QUrl &url) {
        char buf[65536];
        const auto size = lgetxattr(QFile::encodeName(url.toLocalFile()).constData(),"user.xdg.tags",buf,sizeof(buf));
        if (size<=0) return {};
        const auto values=QString::fromUtf8(buf,size).split(',');
        for (const auto &tag:values) {
            for(const auto &label:{"🔴 Red","🟠 Orange","🟡 Yellow","🟢 Green","🔵 Blue","🟣 Purple","🟤 Brown"})
                if(tag==QString::fromUtf8(label)) return tag.section(' ',1).toLower();
        }
        return {};
    }
    void request(const QUrl &url) {
        if(busy.contains(url)) return;
        busy.insert(url);
        auto *watcher=new QFutureWatcher<QString>(this);
        connect(watcher,&QFutureWatcher<QString>::finished,this,[this,url,watcher]{
            const auto color=watcher->result();
            watcher->deleteLater();
            busy.remove(url);
            if(dirty.remove(url)){request(url);return;}
            QStringList icons;
            if(!color.isEmpty()) icons << dir+color+".svg";
            const auto *old=cache.object(url);
            const bool changed=old ? icons!=old->icons : !icons.isEmpty();
            cache.insert(url,new Badge{icons,clock.elapsed()});
            if(changed) Q_EMIT overlaysChanged(url,icons);
        });
        watcher->setFuture(QtConcurrent::run(&pool,&Cove::readTag,url));
    }
public:
    Cove() {
        clock.start();
        events=inotify_init1(IN_NONBLOCK|IN_CLOEXEC);
        if(events>=0){
            auto *notifier=new QSocketNotifier(events,QSocketNotifier::Read,this);
            connect(notifier,&QSocketNotifier::activated,this,[this]{drain();});
            settle.setSingleShot(true);
            connect(&settle,&QTimer::timeout,this,[this]{
                auto urls=pending;pending.clear();
                for(const auto &url:urls){
                    if(busy.contains(url))dirty.insert(url);
                    else if(cache.contains(url))request(url);
                }
            });
        }
        pool.setMaxThreadCount(2);
        auto *notify=new OrgKdeKDirNotifyInterface({}, {},QDBusConnection::sessionBus(),this);
        connect(notify,&OrgKdeKDirNotifyInterface::FilesChanged,this,[this](const QStringList &urls){
            for(const auto &v:urls){
                const QUrl url(v);
                if (busy.contains(url)) dirty.insert(url);
                else if(cache.contains(url)) request(url);
            }
        });
    }
    ~Cove() override { if(events>=0)::close(events); }
    QStringList getOverlays(const QUrl &url) override {
        if (!url.isLocalFile() || !url.host().isEmpty()) return {};
        monitor(url);
        auto *badge=cache.object(url);
        if (!badge || clock.elapsed()-badge->updated>2000) request(url);
        return badge ? badge->icons : QStringList{};
    }
};
#include "cove.moc"
