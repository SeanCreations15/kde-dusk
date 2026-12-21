for (var i = 0; i < targetPanels.length; ++i) {
    var panel = panelById(targetPanels[i]);
    if (panel) panel.remove();
}
