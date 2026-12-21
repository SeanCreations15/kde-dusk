#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQmlPropertyMap>
#include <QTimer>
#include <QQuickWindow>
#include <QImage>
#include <QIcon>
#include <QPalette>
#include <QProcess>
#include <QStandardPaths>
#include <QJsonObject>
#include <QJsonDocument>

extern "C" int show(const char *schema, size_t n, const char *data, size_t m,
                    bool (*save)(const char *), bool smoke) {
    int argc = 1;
    char name[] = "dusk-native";
    char *argv[] = {name, nullptr};
    QGuiApplication app(argc, argv);
    QIcon::setFallbackThemeName("breeze-dark");
    if (QIcon::themeName().isEmpty()) {
        QIcon::setThemeSearchPaths(QStandardPaths::locateAll(QStandardPaths::GenericDataLocation, "icons", QStandardPaths::LocateDirectory) + QIcon::themeSearchPaths());
        QIcon::setThemeName("breeze-dark");
    }
    app.setOrganizationName("Dusk");
    auto palette=app.palette();
    palette.setColor(QPalette::Window,QColor("#181f27"));
    palette.setColor(QPalette::WindowText,QColor("#e2eaf3"));
    app.setPalette(palette);
    auto profile = QJsonDocument::fromJson(QByteArray(data,m));
    if (!profile.isObject()) return 2;
    QQmlPropertyMap bridge;
    QProcess worker;
    bridge.insert("busy",false);
    bridge.insert("response","");
    bridge.insert("error","");
    bridge.insert("request","");
    bridge.insert("status","");
    QObject::connect(&worker,&QProcess::finished,[&](int code,QProcess::ExitStatus status){
        bridge.insert("error",code||status!=QProcess::NormalExit ? QString::fromUtf8(worker.readAllStandardError()) : QString());
        bridge.insert("response",QString::fromUtf8(worker.readAllStandardOutput()));
        bridge.insert("busy",false);
    });
    QObject::connect(&worker,&QProcess::errorOccurred,[&](QProcess::ProcessError){
        bridge.insert("error",worker.errorString());
        bridge.insert("busy",false);
    });
    QObject::connect(&bridge, &QQmlPropertyMap::valueChanged, [&](const QString &key,const QVariant &value){
        if(key!="request" || bridge.value("busy").toBool()) return;
        bridge.insert("request","");
        if(value.toString().startsWith("@")){
            bridge.insert("busy",true);
            worker.start(QCoreApplication::applicationFilePath(),{"--action"});
            worker.write(value.toString().mid(1).toUtf8());
            worker.closeWriteChannel();
            return;
        }
        bridge.insert("status",save(value.toString().toUtf8().constData()) ?
            "Profile saved" : "Save failed. Check profile values and file permissions.");
    });
    QQmlApplicationEngine engine;
    auto ctx = engine.rootContext();
    ctx->setContextProperty("bridge",&bridge);
    ctx->setContextProperty("schema",QJsonDocument::fromJson(QByteArray(schema,n)).object().toVariantMap());
    ctx->setContextProperty("stored",profile.object().toVariantMap());
    ctx->setContextProperty("testing",smoke);
    engine.loadData(R"DUSK(
#include_placeholder
)DUSK");
    if(engine.rootObjects().isEmpty())return 1;
    if(smoke) {
        auto pages=ctx->contextProperty("schema").toMap()["categories"].toList();
        pages << "Layouts" << "Positions" << "Pinned apps" << "Recovery" << "Updates" << "KDE modules";
        for(const auto &key : pages) {
            engine.rootObjects().first()->setProperty("category",key);
            app.processEvents();
        }
        auto window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
        window->setProperty("category",qEnvironmentVariable("DUSK_SMOKE_PAGE","Panel"));
        QTimer::singleShot(300,&app,[window]{
            if (qEnvironmentVariableIsSet("DUSK_SMOKE_PNG")) {
                if(!window->grabWindow().save(qEnvironmentVariable("DUSK_SMOKE_PNG")))QCoreApplication::exit(1);
            }
            QCoreApplication::quit();
        });
    }
    return app.exec();
}
