var result = [];
for (var screen = 0; screen < screenCount; ++screen) {
    var geometry = screenGeometry(screen);
    result.push({
        screen: screen,
        x: geometry.x,
        y: geometry.y,
        width: geometry.width,
        height: geometry.height
    });
}
print(JSON.stringify(result));
