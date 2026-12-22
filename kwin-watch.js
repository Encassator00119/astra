
const PID = 2378;
function report() {
    const wins = workspace.windowList().filter(w => w.normalWindow && !w.minimized && w.pid !== PID
        && (w.onAllDesktops || w.desktops.includes(workspace.currentDesktop)));
    const list = workspace.screens.map(s => {
        const a = workspace.clientArea(KWin.MaximizeArea, s, workspace.currentDesktop), g = s.geometry;
        const here = wins.filter(w => w.output === s);
        return {screen: [g.x, g.y], area: [a.x, a.y, a.width, a.height].map(Math.round),
                busy: here.length > 0, full: here.some(w => w.fullScreen)};
    });
    callDBus("org.astra.Pet", "/pet", "org.astra.Pet", "windows", JSON.stringify(list));
}
function follow(w) {
    for (const s of ["minimizedChanged", "fullScreenChanged", "outputChanged", "desktopsChanged"])
        if (w[s]) w[s].connect(report);
}
workspace.windowList().forEach(follow);
workspace.windowAdded.connect(w => { follow(w); report(); });
workspace.windowRemoved.connect(report);
workspace.currentDesktopChanged.connect(report);
workspace.screensChanged.connect(report);
report();
