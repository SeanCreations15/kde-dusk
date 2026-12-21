var created = [];
for (var i = 0; i < targetScreens.length; ++i) {
    var panel = new Panel;
    panel.screen = targetScreens[i];
    created.push(panel.id);
}
print(JSON.stringify(created));
