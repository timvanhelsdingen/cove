(function(){
var old = panels();
var screens = desktops().map(function(d){return d.screen}).filter(function(n,i,all){return n>=0 && all.indexOf(n)===i});
if (!screens.length) throw Error("No displays");
screens.forEach(function(screen){
var bar = new Panel();
bar.screen=screen;
bar.location="top";
bar.height=32;
bar.floating=false;
bar.addWidget("org.kde.plasma.kickoff");
bar.addWidget("org.kde.plasma.appmenu");
bar.addWidget("org.kde.plasma.panelspacer");
bar.addWidget("org.kde.plasma.systemtray");
var clock=bar.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup=["Appearance"];
clock.writeConfig("showDate",true);
clock.writeConfig("dateFormat","custom");
clock.writeConfig("customDateFormat","ddd d MMM");
clock.writeConfig("dateDisplayFormat",1);
var dock=new Panel();
dock.screen=screen;
dock.location="bottom";
dock.height=64;
dock.alignment="center";
dock.lengthMode="fit";
dock.floating=true;
dock.hiding="none";
dock.opacity="translucent";
var tasks=dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup=["General"];
tasks.writeConfig("launchers",PINS);
dock.addWidget("org.kde.plasma.marginsseparator");
dock.addWidget("org.kde.plasma.trash");
if (dock.lengthMode !== "fit" || dock.widgetIds.length !== 3 || bar.widgetIds.length !== 5) throw Error("Unsupported panel configuration");
});
old.forEach(function(p){p.remove()});
if (WALLPAPER) desktops().forEach(function(d){
d.wallpaperPlugin="org.kde.image";
d.currentConfigGroup=["Wallpaper","org.kde.image","General"];
d.writeConfig("Image",WALLPAPER);
});
print("Cove-applied");
})()
