function writeTree(applet, tree, path) {
    if (!tree) return;
    applet.currentConfigGroup = path;
    var keys = Object.keys(tree.keys || {});
    for (var i = 0; i < keys.length; ++i) {
        if (keys[i] === "SystrayContainmentId") continue;
        var value = tree.keys[keys[i]];
        // KConfig exposes StringList values as comma-joined strings through
        // Plasma's scripting API. Writing that string back makes Task Manager
        // treat the whole list as one malformed launcher, so restore its
        // actual array type before writing.
        if (keys[i] === "launchers" && typeof value === "string") {
            value = value === "" ? [] : value.split(",").filter(function(item) {
                return item !== "";
            });
        }
        applet.writeConfig(keys[i], value);
    }
    var groups = Object.keys(tree.groups || {});
    for (var j = 0; j < groups.length; ++j) {
        writeTree(applet, tree.groups[groups[j]], path.concat([groups[j]]));
    }
    applet.currentConfigGroup = [];
}

function syncTray(widget, tree) {
    if (!tree) return;
    widget.currentConfigGroup = [];
    var trayId = Number(widget.readConfig("SystrayContainmentId", 0));
    if (!trayId) return;
    var tray = desktopById(trayId);
    if (!tray) return;
    writeTree(tray, tree, []);
    tray.reloadConfig();
}

for (var p = 0; p < destinationIds.length; ++p) {
    var panel = panelById(destinationIds[p]);
    if (!panel) continue;
    var props = profile.properties;
    panel.location = props.location;
    panel.height = props.height;
    panel.lengthMode = props.lengthMode;
    panel.alignment = props.alignment;
    panel.offset = props.offset;
    panel.hiding = props.hiding;
    if (typeof props.floating === "boolean") panel.floating = props.floating;
    if (props.opacity) panel.opacity = props.opacity;
    if (props.fixedWidthPercent > 0 && props.fixedWidthPercent <= 100) {
        var width = Math.round(screenGeometry(panel.screen).width * props.fixedWidthPercent / 100);
        if (width < panel.minimumLength) panel.minimumLength = width;
        panel.maximumLength = width;
        panel.minimumLength = width;
        panel.length = width;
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
    var structureMatches = widgets.length === profile.widgets.length;
    if (structureMatches) {
        for (var i = 0; i < widgets.length; ++i) {
            if (widgets[i].type !== profile.widgets[i].type) {
                structureMatches = false;
                break;
            }
        }
    }
    if (!structureMatches) {
        for (var r = widgets.length - 1; r >= 0; --r) widgets[r].remove();
        widgets = [];
        for (var a = 0; a < profile.widgets.length; ++a) {
            widgets.push(panel.addWidget(profile.widgets[a].type));
        }
    }
    for (var w = 0; w < profile.widgets.length; ++w) {
        var widget = widgets[w];
        var expected = profile.widgets[w];
        writeTree(widget, expected.config, []);
        syncTray(widget, expected.trayConfig);
        widget.reloadConfig();
    }
    panel.currentConfigGroup = ["General"];
    panel.writeConfig("AppletOrder", widgets.map(function(widget) {
        return widget.id;
    }).join(";"));
    panel.currentConfigGroup = [];
}
