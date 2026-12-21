#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQmlPropertyMap>
#include <QTimer>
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
    app.setOrganizationName("Dusk");
    auto profile = QJsonDocument::fromJson(QByteArray(data,m));
    if (!profile.isObject()) return 2;
    QQmlPropertyMap bridge;
    QProcess worker;
    worker.setProcessChannelMode(QProcess::MergedChannels);
    auto env = QProcessEnvironment::systemEnvironment();
    env.insert("PYTHONPATH", QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation)+"/kde-dusk/editor.pyz");
    worker.setProcessEnvironment(env);
    bridge.insert("busy",false);
    bridge.insert("result","");
    QObject::connect(&worker,&QProcess::finished,[&](int code,QProcess::ExitStatus){
        bridge.insert("busy",false);
        bridge.insert("result",(code ? QString("Operation failed\n") : QString("Completed\n"))+
                      QString::fromUtf8(worker.readAll()).trimmed());
    });
    QObject::connect(&worker,&QProcess::errorOccurred,[&](QProcess::ProcessError){
        bridge.insert("busy",false);
        bridge.insert("result",worker.errorString());
    });
    bridge.insert("request", "");
    bridge.insert("status", "");
    QObject::connect(&bridge, &QQmlPropertyMap::valueChanged, [&](const QString &key,const QVariant &value){
        if (key!="request" || bridge.value("busy").toBool()) return;
        if(value=="check" || value=="apply"){
            QStringList args{"-m","panel_sync.dusk","--profile",
                QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)+"/kde-dusk/profile.json"};
            if(value=="apply") args<<"--apply";
            bridge.insert("request","");
            bridge.insert("result","");
            bridge.insert("busy",true);
            worker.start("python3",args);
            return;
        }
        if (value.toString()=="advanced") {app.exit(42);return;}
        bridge.insert("status",save(value.toString().toUtf8().constData()) ?
            "Profile saved" : "Save failed. Check values or use the full editor.");
        bridge.insert("request","");
    });
    QQmlApplicationEngine engine;
    auto ctx = engine.rootContext();
    ctx->setContextProperty("bridge",&bridge);
    ctx->setContextProperty("schema",QJsonDocument::fromJson(QByteArray(schema,n)).object().toVariantMap());
    ctx->setContextProperty("stored",profile.object().toVariantMap());
    engine.loadData(R"DUSK(
#include_placeholder
)DUSK");
    if(engine.rootObjects().isEmpty())return 1;
    if(smoke) {
        for(const auto &key : ctx->contextProperty("schema").toMap()["categories"].toList()) {
            engine.rootObjects().first()->setProperty("category",key);
            app.processEvents();
        }
        QTimer::singleShot(300,&app,&QCoreApplication::quit);
    }
    return app.exec();
}
