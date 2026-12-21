function readTree(applet, path) {
    applet.currentConfigGroup = path;
    var result = {keys: {}, groups: {}};
    var ignoredKeys = {
        activityId: true, formfactor: true, immutability: true,
        lastScreen: true, location: true, plugin: true,
        popupHeight: true, popupWidth: true,
        SystrayContainmentId: true, wallpaperplugin: true
    };
    var keys = applet.configKeys.concat([]);
    for (var i = 0; i < keys.length; ++i) {
        if (ignoredKeys[keys[i]]) continue;
        var value = applet.readConfig(keys[i], "");
        if (value === undefined || value === null) value = "";
        result.keys[keys[i]] = value;
    }
    var groups = applet.configGroups.concat([]);
    for (var j = 0; j < groups.length; ++j) {
        if (groups[j] === "Applets" || groups[j] === "ConfigDialog"
                || groups[j] === "Shortcuts") continue;
        result.groups[groups[j]] = readTree(applet, path.concat([groups[j]]));
    }
    applet.currentConfigGroup = [];
    return result;
}

function trayTree(widget) {
    widget.currentConfigGroup = [];
    var trayId = Number(widget.readConfig("SystrayContainmentId", 0));
    if (!trayId) return null;
    var tray = desktopById(trayId);
    return tray ? readTree(tray, []) : null;
}

var result = [];
for (var i = 0; i < panelIds.length; ++i) {
    var panel = panelById(panelIds[i]);
    if (!panel) continue;
    var screen = panel.screen;
    // Plasma retains panels for disconnected outputs. Their screen may be -1
    // or the old index beyond the current screenCount, and config reads can
    // crash plasmashell while the output is absent.
    if (screen < 0 || screen >= screenCount) {
        result.push({id: panel.id, screen: screen, properties: {}, widgets: []});
        continue;
    }
    var widgets = panel.widgets().concat([]);
    var byId = {};
    for (var wi = 0; wi < widgets.length; ++wi) byId[widgets[wi].id] = widgets[wi];
    panel.currentConfigGroup = ["General"];
    var order = String(panel.readConfig("AppletOrder", "")).split(";");
    panel.currentConfigGroup = [];
    var ordered = [];
    for (var oi = 0; oi < order.length; ++oi) {
        if (byId[order[oi]]) {
            ordered.push(byId[order[oi]]);
            delete byId[order[oi]];
        }
    }
    for (var remaining in byId) ordered.push(byId[remaining]);
    widgets = ordered;
    var widgetResult = [];
    for (var j = 0; j < widgets.length; ++j) {
        var widget = widgets[j];
        var config = readTree(widget, []);
        // Digital Clock removes dateDisplayFormat from KConfig when the user
        // selects its default, Adaptive. Preserve that semantic default in
        // the snapshot so it can be copied over an explicitly stored value
        // such as BesideTime on another panel.
        if (widget.type === "org.kde.plasma.digitalclock") {
            widget.currentConfigGroup = ["Appearance"];
            if (!config.groups.Appearance) {
                config.groups.Appearance = {keys: {}, groups: {}};
            }
            config.groups.Appearance.keys.dateDisplayFormat = String(
                widget.readConfig("dateDisplayFormat", "Adaptive") || "Adaptive"
            );
            widget.currentConfigGroup = [];
        }
        widgetResult.push({
            type: widget.type,
            index: j,
            config: config,
            trayConfig: widget.type === "org.kde.plasma.systemtray"
                ? trayTree(widget) : null
        });
    }
    result.push({
        id: panel.id,
        screen: screen,
        properties: {
            location: panel.location,
            height: panel.height,
            lengthMode: panel.lengthMode,
            alignment: panel.alignment,
            offset: panel.offset,
            floating: panel.floating,
            opacity: panel.opacity,
            fixedWidthPercent: panel.lengthMode === "custom" &&
                (panel.location === "top" || panel.location === "bottom") &&
                panel.minimumLength > 0 && panel.minimumLength === panel.maximumLength
                ? Math.round(1000 * panel.minimumLength / screenGeometry(screen).width) / 10
                : undefined,
            hiding: panel.hiding
        },
        widgets: widgetResult
    });
}
print(JSON.stringify(result));
