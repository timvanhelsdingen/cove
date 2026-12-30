(function(){
var ps=panels(), prefix='org.kde.plasma.';
function types(p){return p.widgets().map(function(w){return w.type.slice(prefix.length)}).sort().join(',')}
function item(p,name){return p.widgets().filter(function(w){return w.type===prefix+name})[0]}
var ds=ps.filter(function(p){return p.location==='bottom' && item(p,'icontasks')});
var pairs=ds.map(function(d){
    var tops=ps.filter(function(p){return p.screen===d.screen && p.location==='top'});
    d.currentConfigGroup=['CoveManager'];
    var mac=types(d)==='icontasks,marginsseparator,trash' && d.floating && d.lengthMode==='fit' &&
        tops.length===1 && types(tops[0])==='appmenu,digitalclock,kickoff,panelspacer,systemtray';
    var win=types(d)==='digitalclock,icontasks,kickoff,marginsseparator,systemtray,trash' &&
        !tops.length && d.readConfig('mode','')==='windows';
    if (d.locked || d.screen<0 || (mac && tops[0].locked) || (!mac && !win)) throw Error('Unsupported or locked panel');
    return {dock:d,top:tops[0],mode:mac?'mac':'windows'};
});
if (!pairs.length || pairs.some(function(x){return x.mode!==pairs[0].mode}))throw Error('Mixed layouts');

if(target && target!==pairs[0].mode){
    var made=[];
    function panel(screen,edge,size){
        var p=new Panel();made.push(p);p.screen=screen;p.location=edge;p.height=size;
        p.floating=false;p.lengthMode='fill';p.hiding='none';return p;
    }
    function add(p,name,source){
        var w=p.addWidget(prefix+name);
        if(!w || w.type!==prefix+name)throw Error('Missing widget '+name);
        if(source){
            source.currentConfigGroup=['General'];w.currentConfigGroup=['General'];
            source.configKeys.forEach(function(k){
                var value=source.readConfig(k);
                if(name==='icontasks' && typeof value==='string' && value &&
                   ['launchers','groupingAppIdBlacklist','groupingLauncherUrlBlacklist'].indexOf(k)>=0)value=value.split(',');
                w.writeConfig(k,value);
            });
            w.reloadConfig();
        }
        return w;
    }
    try{
        pairs.forEach(function(pair){
            var d=pair.dock,oldbar=pair.top||d,win=target==='windows';
            d.currentConfigGroup=['CoveManager'];
            var h=win?d.height:Number(d.readConfig('size',64));
            var hiding=win?d.hiding:d.readConfig('visibility','none');
            var bar=panel(d.screen,win?'bottom':'top',win?46:32);
            add(bar,'kickoff',item(oldbar,'kickoff'));
            if(!win){add(bar,'appmenu');add(bar,'panelspacer')}
            var dock=win?bar:panel(d.screen,'bottom',h);
            if(win){
                dock.alignment='left';dock.currentConfigGroup=['CoveManager'];
                dock.writeConfig('size',h);dock.writeConfig('visibility',hiding);dock.writeConfig('mode','windows');
            }else{
                dock.alignment='center';dock.lengthMode='fit';dock.floating=true;
                dock.opacity='translucent';dock.hiding=hiding;
            }
            add(dock,'icontasks',item(d,'icontasks'));
            add(dock,'marginsseparator');add(dock,'trash',item(d,'trash'));
            add(bar,'systemtray');add(bar,'digitalclock',item(oldbar,'digitalclock'));
            if(dock.widgetIds.length!==(win?6:3)||(!win&&bar.widgetIds.length!==5))throw Error('Incomplete layout');
        });
    }catch(e){made.forEach(function(p){p.remove()});throw e}
    pairs.forEach(function(pair){if(pair.top)pair.top.remove();pair.dock.remove()});
}
print(target||pairs[0].mode);
})()
