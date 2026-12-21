import QtQuick
import QtQuick.Controls.Basic as C
import QtQuick.Layouts
import QtQuick.Dialogs as D
import org.kde.kirigami as K

C.ApplicationWindow {
    id: win
    width: testing?1110:Math.min(Screen.width,1110); height: testing?900:Math.min(Screen.height,900); minimumWidth: 860; minimumHeight: 610
    visible: true
    font.pixelSize:14
    palette.light:"#39495c"
    palette.mid:"#334255"
    palette.dark:"#9dbddc"
    palette.midlight:"#445264"
    palette.highlight:"#6383a4"
    palette.window: "#181f27"
    palette.windowText: "#e2eaf3"
    palette.base: "#131a21"
    palette.text: "#e2eaf3"
    palette.button: "#2c3947"
    palette.buttonText: "#e2eaf3"

    palette.highlightedText: "#ffffff"
    palette.placeholderText: "#a3b6c9"
    title: "Dusk  ·  " + schema.version
    property var draft: Object.assign({},schema.defaults,stored)
    property bool dirty: false
    property bool saved: false
    property string category:"Panel"
    property string op:""
    property string arg:""
    property string message:"Changes stay in your draft until you save and apply."
    property var review:({})
    property var current:({})
    property var monitors:[]
    property var overrides:({})
    property var modules:[]
    property var history:[]
    property bool automatic:schema.automatic
    property string pending:""
    property string warning:""
    property string selected:""
    property string colourKey:""
    property int focusZone:-1
    property string moving:""
    property string before:""
    property bool running:bridge.busy
    property var monitor:monitors[display.currentIndex] || ({name:"Qt",pixels:Screen.width*Screen.devicePixelRatio,scale:Screen.devicePixelRatio})
    property real scaling:overrides[monitor.name] || monitor.scale*100
    property real logical:Math.round(monitor.pixels*100/scaling)
    property var groups:positions(draft)
    property var areas:["Left","Centre","Right"]
    property var special:["Layouts","Positions","Pinned apps","KDE modules","Recovery","Updates"]
    property var desktopPages:schema.categories.filter(c=>schema.targets[schema.pages[c][0][0]]!==undefined)
    property bool desktop:desktopPages.includes(category)
    function positions(o) {
        if(o.zones.length===3)return o.zones
        let g=[[],[],[]]
        for(let k of schema.widgets){
            if(!o[k] || o[k]==="Hidden")continue
            let i=k==="clock"?areas.indexOf(o.clock):["launcher","pager","tasks","windowlist","activitypager","appmenu"].includes(k)?0:2
            if(k==="clock" && i===0)g[0].unshift(k)
            else g[i].push(k)
        }
        return g
    }
    function change(patch) {
        draft=Object.assign({},draft,patch)
        dirty=true
    }
    function setField(k,v) {
        if(schema.targets[k]){
            let values=Object.assign({},draft.desktopChanges)
            if(v===undefined)delete values[k];else values[k]=v
            change({desktopChanges:values})
            return
        }
        let next={};next[k]=v
        if(schema.widgets.includes(k)){
            history=[]
            if(draft.zones.length) {
                let zones=groups.map(group=>group.filter(x=>x!==k))
                if(v!==false && v!=="Hidden"){
                    let index=k==="clock"?areas.indexOf(v):groups.findIndex(g=>g.includes(k))
                    if(index<0)index=["launcher","tasks","pager","windowlist","activitypager","appmenu"].includes(k)?0:2
                    let old=groups[index].indexOf(k)
                    zones[index].splice(old<0?zones[index].length:old,0,k)
                }
                next.zones=zones
            }
        }
        change(next)
    }
    function moveWidget(k,z,anchor){
        if(!k||z<0||anchor===k)return
        let g=groups.map(a=>a.filter(t=>t!==k))
        let i=g[z].indexOf(anchor)
        g[z].splice(i<0?g[z].length:i,0,k)
        history=history.slice(-29).concat([{zones:groups,clock:draft.clock}])
        change({zones:g,clock:k==="clock"?areas[z]:draft.clock})
    }
    function movePin(i,j){
        let list=draft.pins.slice()
        let app=list.splice(i,1)[0]
        if(j>=0)list.splice(j,0,app)
        change({pins:list})
    }
    function save(){
        bridge.request=JSON.stringify(draft)
        saved=bridge.status==="Profile saved"
        dirty=!saved
        message=bridge.status
    }
    function call(name,param){
        if(running)return
        op=name;arg=param||""
        bridge.request="@"+JSON.stringify({op:name,arg:arg,profile:draft,reviewed:review})
    }
    function ask(action,text){
        pending=action;warning=text;confirm.open()
    }
    onRunningChanged:{
        if(running||!op)return
        let action=op
        op=""
        if(bridge.error || !bridge.response){
            message=action==="screens"?"Using Qt screen information.":bridge.error||"Operation failed"
            return
        }
        let value=JSON.parse(bridge.response)
        if(action==="screens"){
            let name=monitor.name
            // Keep the primary selected initially, but list outputs in desktop order.
            let primary=value[0]?.name
            monitors=value.slice().sort((a,b)=>a.x-b.x || a.y-b.y)
            let index=monitors.findIndex(s=>s.name===name)
            display.currentIndex=index>=0?index:Math.max(0,monitors.findIndex(s=>s.name===primary))
        }else if(action==="read")current=value
        else if(action==="modules")modules=value
        else if(action==="import"){draft=value;history=[];dirty=true;message="Profile imported"}
        else if(action==="pins"){change({pins:value});message="Loaded primary pins"}
        else if(action==="review" || action==="reviewRestore"){
            review=value
            if(!Object.keys(value).length){message="No changes to apply";return}
            ask(action==="review"?"desktop":"restoreDesktop",Object.keys(value).map(k=>k+"    "+(value[k][0]??"Inherited")+" → "+(value[k][1]??"Inherited")).join("\n"))
        }else {
            if(action==="updates"&&arg)automatic=arg==="on"
            if(action==="rollback")automatic=false
            message=String(value)
        }
    }
    Component.onCompleted:if(!testing)Qt.callLater(()=>call("screens"))
    Connections {
        target: Qt.application
        function onScreensChanged(){if(!testing)refreshTimer.restart()}
    }
    Timer {id:refreshTimer;interval:800;onTriggered:if(!running)call("screens");else restart()}
    onCategoryChanged:settings.contentItem.contentY=0
    onClosing:function(e){if(running)e.accepted=false;else if(dirty){e.accepted=false;ask("discard","Discard unsaved changes?")}}
    C.Dialog {
        id:confirm;anchors.centerIn:parent;width:550;modal:true
        title:"Confirm changes"
        standardButtons:C.Dialog.Yes|C.Dialog.Cancel
        contentItem:C.ScrollView {
            implicitHeight:Math.min(340,details.implicitHeight+24)
            C.TextArea{id:details;text:win.warning;readOnly:true;wrapMode:TextEdit.Wrap}
        }
        onAccepted:{
            if(pending==="discard"){dirty=false;win.close()}
            else if(pending==="reset"){draft=Object.assign({},schema.defaults);dirty=true;history=[]}
            else call(pending,arg)
        }
    }
    D.FileDialog{
        id:files
        property string mode
        nameFilters:["Dusk JSON (*.json)"]
        function choose(m){
            mode=m
            fileMode=m==="export"?D.FileDialog.SaveFile:D.FileDialog.OpenFile
            if(m==="restore"||m==="reviewRestore")currentFolder="file://"+schema.snapshots+(m==="restore"?"/dusk":"/workspace")
            open()
        }
        onAccepted:{
            let url=selectedFile.toString()
            if(!url.startsWith("file:///"))return
            arg=decodeURIComponent(url.slice(7))
            if(mode==="restore")ask("restore","Replace widgets on connected panels with this trusted snapshot?\n"+arg)
            else call(mode,arg)
        }
    }
    D.ColorDialog{id:picker;onAccepted:setField(colourKey,selectedColor.toString())}
    component Tile:Rectangle{
        id:tile
        required property string modelData
        required property int zone
        height:30
        width:icons.width+10
        radius:6
        color:win.moving===modelData?"#476783":handle.containsMouse?"#374a60":"transparent"
        border.color:win.before===modelData&&win.focusZone===zone?"#b9e2ff":"transparent"
        C.ToolTip.visible:handle.containsMouse&&!handle.pressed
        C.ToolTip.text:schema.names[modelData]
        C.ToolTip.delay:350
        Row{
            id:icons;anchors.centerIn:parent;spacing:9
            C.Label{visible:tile.modelData==="clock";text:"21:48";font.weight:Font.DemiBold;color:win.draft.Text}
            Repeater{
                model:({clock:[],launcher:["start-here-kde"],tasks:["system-file-manager","internet-web-browser","utilities-terminal"],tray:["network-wireless","audio-volume-high","arrow-up"],media:["media-playback-start"],pager:["view-grid"],trash:["user-trash"],desktop:["user-desktop"],clipboard:["edit-paste"],calendar:["view-calendar"],notifications:["notifications"],appmenu:["application-menu"],keyboardlayout:["input-keyboard"],devicenotifier:["drive-removable-media"],lock_logout:["system-lock-screen"]})[tile.modelData]||["view-list-icons"]
                delegate:K.Icon{required property string modelData;source:modelData;width:tile.modelData==="tray"?16:20;height:width;isMask:tile.modelData==="tray";color:win.draft.Text}
            }
        }
        MouseArea {
            id:handle;hoverEnabled:true;anchors.fill:parent;cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
            property real sy
            onPressed:function(m){sy=m.y;win.selected=tile.modelData;win.moving=tile.modelData}
            onPositionChanged:function(m){
                if(!pressed)return
                let point=mapToItem(bar,m.x,m.y)
                let z=point.x<panelFace.x||point.x>=panelFace.x+panelFace.width||point.y<0||point.y>=bar.height?-1:Math.floor((point.x-panelFace.x)*3/panelFace.width)
                win.focusZone=z;win.before=""
                if(z>=0){
                    let row=zoneRows.itemAt(z).holder
                    let rx=mapToItem(row,m.x,m.y).x
                    for(let child of row.children)if(child.modelData && child.modelData!==tile.modelData && rx<child.x+child.width/2){win.before=child.modelData;break}
                }
            }
            function clear(){win.moving="";win.focusZone=-1;win.before=""}
            onReleased:{let z=win.focusZone;let k=win.moving;let a=win.before;clear();if(z>=0)Qt.callLater(()=>win.moveWidget(k,z,a))}
            onCanceled:clear()
        }
    }
    readonly property color muted:"#a2b1c5"
    readonly property color accent:"#adceec"
    readonly property bool preview: !search.text && !desktop && !["KDE modules","Recovery","Updates"].includes(category)
    readonly property var pages:["Panel","Layouts","Positions","Widgets","Pinned apps","Tasks","Interaction","Clock","Colours","Window focus","Snap & edges","Decorations","Effects","Notifications","Search & clipboard","KDE modules","Recovery","Updates"]
    readonly property var symbols:["panel-fit-width","view-grid","transform-move","object-group","pin","view-list-icons","input-mouse","clock","color-picker","window","snap-orthogonal","window-duplicate","contrast","notifications","edit-find","configure","document-revert","view-refresh"]
    function navigate(page) {
        search.clear()
        category=page
        if(page==="KDE modules")call("modules")
    }
    function cycle(step) {
        navigate(pages[(pages.indexOf(category)+step+pages.length)%pages.length])
    }
    Shortcut {sequence:"Ctrl+PgDown";enabled:!win.running;onActivated:win.cycle(1)}
    Shortcut {sequence:"Ctrl+PgUp";enabled:!win.running;onActivated:win.cycle(-1)}
    Shortcut {sequence:"Ctrl+F";onActivated:{search.forceActiveFocus();search.selectAll()}}
    Shortcut {sequence:"Ctrl+S";enabled:!win.running&&!confirm.visible&&!files.visible&&!picker.visible;onActivated:win.save()}
    component ActionButton:C.Button {
        id:btn
        implicitHeight:36
        horizontalPadding:14
        font.pixelSize:13
        font.weight:Font.Medium
        opacity:enabled?1:0.48
        background:Rectangle {
            radius:8
            color:btn.highlighted?(btn.hovered?"#c7e3ff":"#a7c8e7"):(btn.down?"#394b61":btn.hovered?"#304052":"#242e3c")
            border.color:btn.visualFocus?"white":btn.highlighted?color:"#354253"
            Behavior on color {ColorAnimation{duration:110}}
        }
        contentItem:Text{text:btn.text; font:btn.font; color:btn.highlighted?"#101e2e":"#e2eaf5";verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight}
    }
    component Choice:C.ComboBox {
        id:choiceBox
        implicitHeight:36
        rightPadding:32
        background:Rectangle{color:choiceBox.hovered?"#35465a":"#273443";radius:7;border.color:choiceBox.visualFocus?win.accent:"#374659"}
        indicator:Text{text:"⌄";font.pixelSize:19;color:win.accent;x:choiceBox.width-24;y:(choiceBox.height-height)/2-3}
    }
    component ValueBox:C.SpinBox {
        id:numberBox
        implicitHeight:36
        background:Rectangle{radius:7;color:"#121a25";border.color:numberBox.activeFocus?win.accent:"#364559"}
        up.indicator:Rectangle{
            x:numberBox.width-width;implicitWidth:36;height:numberBox.height;radius:7;color:numberBox.up.hovered?"#374c64":"#293849"
            Text{anchors.centerIn:parent;text:"+";color:parent.enabled?win.accent:"#66788d";font.pixelSize:20}
        }
        down.indicator:Rectangle{
            implicitWidth:36;height:numberBox.height;radius:7;color:numberBox.down.hovered?"#374c64":"#293849"
            Text{anchors.centerIn:parent;text:"−";color:parent.enabled?win.accent:"#66788d";font.pixelSize:20}
        }
    }
    component Hint:C.Label{color:win.muted;font.pixelSize:13}
    Rectangle{anchors.fill:parent;color:"#111720"}
    RowLayout{
        anchors.fill:parent;spacing:0
        Rectangle{
            Layout.preferredWidth:222;Layout.fillHeight:true;color:"#171e29"
            Rectangle{anchors.right:parent.right;height:parent.height;width:1;color:"#27313f"}
            ColumnLayout{
                anchors.fill:parent;anchors.margins:14;spacing:10
                RowLayout{
                    Layout.leftMargin:10;Layout.preferredHeight:48;spacing:12
                    Item{
                        implicitWidth:34;implicitHeight:34
                        Rectangle{width:30;height:30;radius:15;color:"#b8d8f4";y:2}
                        Rectangle{width:27;height:27;radius:14;color:"#171e29";x:8;y:-2}
                        Text{x:18;y:4;text:"✦";font.pixelSize:15;color:"#bedaf2"}
                    }
                    C.Label{text:"Dusk";font.pixelSize:24;font.weight:Font.DemiBold;font.letterSpacing:0.4}
                }
                C.TextField{
                    id:search;objectName:"settingsSearch";onTextChanged:settings.contentItem.contentY=0;placeholderText:"Search settings";Layout.fillWidth:true;leftPadding:34;rightPadding:34;implicitHeight:38
                    background:Rectangle{radius:9;color:"#101620";border.color:search.activeFocus?win.accent:"#303b4b"}
                    K.Icon{source:"edit-find";width:16;height:16;anchors.left:parent.left;anchors.leftMargin:10;anchors.verticalCenter:parent.verticalCenter;isMask:true;color:win.muted}
                    C.ToolButton{visible:search.text.length>0;text:"×";anchors.right:parent.right;height:parent.height;onClicked:search.clear();Accessible.name:"Clear search"}
                    Keys.onEscapePressed:clear()
                }
                ListView{
                    id:nav; Layout.fillHeight:true;Layout.fillWidth:true;clip:true
                    model:win.pages;currentIndex:win.pages.indexOf(win.category)
                    delegate:Column{
                        required property string modelData
                        required property int index
                        width:nav.width-5
                        Hint{
                            visible:text!=="";height:visible?32:0;leftPadding:11;topPadding:11
                            text:({0:"WORKSPACE",4:"PANEL DETAILS",9:"DESKTOP",16:"SYSTEM"})[index]||""
                            font.pixelSize:10;font.letterSpacing:1.5;font.weight:Font.DemiBold
                        }
                        C.ItemDelegate{
                            id:link;width:parent.width;height:32
                            highlighted:!search.text&&win.category===modelData
                            Accessible.name:modelData
                            background:Rectangle{radius:8;color:link.highlighted?"#2b4057":link.hovered?"#232f3e":"transparent";border.color:link.visualFocus?win.accent:"transparent";Behavior on color{ColorAnimation{duration:100}}}
                            contentItem:RowLayout{
                                spacing:12
                                K.Icon{source:win.symbols[index];isMask:true;color:link.highlighted?win.accent:win.muted;Layout.preferredWidth:17;Layout.preferredHeight:17}
                                C.Label{Layout.fillWidth:true;text:modelData;font.pixelSize:13;font.weight:link.highlighted?Font.DemiBold:Font.Normal;color:link.highlighted?"#c6e1fc":"#d2dce8"}
                            }
                            onClicked:win.navigate(modelData)
                        }
                    }
                    C.ScrollBar.vertical:C.ScrollBar{width:5;policy:nav.contentHeight>nav.height?C.ScrollBar.AlwaysOn:C.ScrollBar.AlwaysOff}
                }
                ActionButton{
                    id:profiles;objectName:"profileOptions";enabled:!win.running;text:"Profile options   ⌃";Layout.fillWidth:true;onClicked:profileMenu.open()
                    C.Menu{
                        id:profileMenu;y:-height;width:profiles.width
                        C.MenuItem{text:"Import profile…";onTriggered:files.choose("import")}
                        C.MenuItem{text:"Export profile…";onTriggered:files.choose("export")}
                        C.MenuSeparator{}
                        C.MenuItem{text:"Reset to Dusk…";onTriggered:ask("reset","Reset the entire draft to Dusk defaults?")}
                    }
                }
            }
        }
        ColumnLayout{
            Layout.fillWidth:true;Layout.fillHeight:true;Layout.margins:win.width<980?16:26;spacing:16
            enabled:!win.running
            RowLayout{
                Layout.fillWidth:true;spacing:8
                C.Label{Layout.fillWidth:true;text:search.text?"Search results":win.category;font.pixelSize:26;font.weight:Font.DemiBold;elide:Text.ElideRight}
                Choice{id:display;objectName:"displays";visible:win.preview;model:win.monitors.length?win.monitors.map(m=>m.name+"   ·   "+Math.round(m.scale*100)+"%"):["Qt display"];Layout.preferredWidth:win.width<980?146:184;Accessible.name:"Preview display"}
                ActionButton{text:"Refresh";visible:win.preview;onClicked:call("screens")}
                ActionButton{
                    id:scaleBtn;objectName:"previewScale";visible:win.preview;text:win.overrides[win.monitor.name]?"Scale "+Math.round(win.scaling)+"%":"Scale · Auto"
                    onClicked:scalePopup.open()
                    C.Popup{
                        id:scalePopup;x:scaleBtn.width-width;y:scaleBtn.height+6;padding:16
                        background:Rectangle{color:"#232f3e";border.color:"#44546b";radius:10}
                        contentItem:ColumnLayout{
                            C.Label{text:"Preview scale";font.bold:true}
                            C.CheckBox{text:"Use detected scale";checked:!win.overrides[win.monitor.name];onClicked:{
                                let overrides=Object.assign({},win.overrides)
                                if(checked)delete overrides[win.monitor.name];else overrides[win.monitor.name]=win.scaling
                                win.overrides=overrides
                            }}
                            ValueBox{from:25;to:800;editable:true;enabled:!!win.overrides[win.monitor.name];value:Math.round(win.scaling);Accessible.name:"Preview scale percent"
                                onValueModified:{let o=Object.assign({},win.overrides);o[win.monitor.name]=value;win.overrides=o}}
                            Hint{text:"KDE display settings stay unchanged."}
                        }
                    }
                }
            }
            Rectangle{
                id:bar;objectName:"preview";visible:win.preview;Layout.fillWidth:true;Layout.preferredHeight:Math.max(116,Math.min(188,win.height*0.19));radius:14;color:"transparent";clip:true
                Canvas{
                    anchors.fill:parent
                    onWidthChanged:requestPaint()
                    onHeightChanged:requestPaint()
                    onPaint:{
                        let c=getContext("2d"), w=width,h=height
                        c.reset(); c.save(); c.beginPath();c.roundedRect(0,0,w,h,14,14);c.clip()
                        let sky=c.createLinearGradient(0,0,0,h)
                        sky.addColorStop(0,"#263b5c");sky.addColorStop(.5,"#778baa");sky.addColorStop(.78,"#c5bdc3");sky.addColorStop(1,"#8e9ab2")
                        c.fillStyle=sky;c.fillRect(0,0,w,h)
                        for(let i=1;i<67;i++){
                            c.fillStyle="rgba(233,246,255,0.6)";c.fillRect((i*179.17)%w,(i*i*9.31)%(h*.46),i%3?1:1.6,1.3)
                        }
                        c.fillStyle="#e7ecf1";c.beginPath();c.arc(w*.71,h*.4,h*.105,0,Math.PI*2);c.fill()
                        function ridge(points,col){
                            c.fillStyle=col;c.beginPath();c.moveTo(0,h)
                            for(let i=0;i<points.length;i+=2)c.lineTo(w*points[i],h*points[i+1])
                            c.lineTo(w,h);c.closePath();c.fill()
                        }
                        ridge([0,.54,.09,.38,.17,.55,.25,.48,.35,.67,.41,.58,.46,.64,.56,.5,.59,.54,.64,.48,.72,.63,.8,.5,.94,.62,1,.43],"#657893")
                        ridge([0,.43,.07,.52,.14,.49,.2,.59,.27,.62,.37,.77,.5,.67,.54,.71,.64,.63,.74,.69,.86,.44,.89,.47,.95,.35,1,.41],"#455b76")
                        ridge([0,.53,.12,.63,.18,.72,.3,.76,.39,.84,.48,.81,.56,.87,.69,.73,.77,.69,.85,.57,.93,.63,1,.51],"#30465f")
                        ridge([0,.68,.12,.77,.24,.88,.33,.89,.46,.96,.57,.92,.68,.88,.79,.77,.91,.73,1,.63],"#203349")
                        c.restore()
                    }
                }
                Rectangle{
                    id:panelFace
                    width:bar.width*win.draft.width/100;height:Math.min(bar.height-12,Math.max(32,win.draft.height))
                    x:(win.draft.alignment==="left"?0:win.draft.alignment==="right"?bar.width-width:(bar.width-width)/2)+(win.draft.alignment==="right"?-1:1)*bar.width*win.draft.offset/win.logical
                    y:win.draft.edge==="top"?8:bar.height-height-8
                    radius:win.draft.floating?11:2;color:win.draft.Window;opacity:win.draft.opacity==="opaque"?1:0.88;border.color:"#40ffffff"
                }
                    Repeater{
                        id:zoneRows;model:3
                        delegate:Rectangle{
                            id:column
                            required property int index
                            property alias holder:items
                            width:panelFace.width/3;height:bar.height;x:panelFace.x+index*width;clip:true
                            color:win.focusZone===index?"#604877a1":"transparent"
                            border.color:win.focusZone===index?"#b2e1ff":"transparent"
                            Row{
                                id:items;spacing:4
                                scale:Math.min(1,(column.width-10)/Math.max(1,implicitWidth))
                                anchors.horizontalCenter:parent.horizontalCenter
                                anchors.horizontalCenterOffset:column.index===1?0:(column.index===0?-1:1)*Math.max(0,(column.width-width*scale)/2-10)
                                y:panelFace.y+(panelFace.height-height)/2
                                Repeater{model:win.groups[column.index];delegate:Tile{zone:column.index}}
                            }
                            C.Label {visible:!!win.moving;x:12;y:win.draft.edge==="top"?bar.height-32:12;color:"#ffffff";text:win.areas[column.index]+(win.focusZone===column.index?(win.before?" · Before "+schema.names[win.before]:" · Drop here"):"")}
                        }
                    }
                }
                RowLayout{
                    visible:win.preview;Layout.fillWidth:true;Layout.topMargin:-7
                    Hint{text:"Drag widgets to reposition";Layout.fillWidth:true}
                    Hint{text:Math.round(win.logical*win.draft.width/100)+" × "+win.draft.height+" logical px"}
                }
                C.ScrollView{
                    id:settings;clip:true; Layout.fillHeight:true;Layout.fillWidth:true;contentWidth:availableWidth
                    ColumnLayout{
                        width:settings.availableWidth-6;spacing:5
                        RowLayout{
                            visible:win.desktop||search.text.length>0
                            ActionButton{text:"Read page";visible:win.desktop;onClicked:call("read",win.category)}
                            ActionButton{text:"Clear selection";onClicked:change({desktopChanges:{}})}
                            ActionButton{text:"Review desktop ("+Object.keys(win.draft.desktopChanges).length+")";onClicked:call("review")}
                        }
                        Hint{visible:win.desktop;Layout.fillWidth:true;wrapMode:Text.Wrap;text:"Tick the settings you want to change, then review them before applying."}
                        Flow{
                            visible:win.category==="Colours"&&!search.text;Layout.fillWidth:true;spacing:6
                            Repeater{model:Object.keys(schema.palettes);delegate:ActionButton{
                                required property string modelData;text:modelData;onClicked:{
                                    let colors={};for(let f of schema.pages.Colours)colors[f[0]]=f[2]
                                    change(Object.assign(colors,schema.palettes[modelData]))
                                }}}
                            ActionButton{text:"Activate colours";onClicked:ask("colours","Apply these colours across KDE?")}
                        }
                        Repeater{
                            id:fields
                            model:search.text?schema.categories.reduce((a,k)=>a.concat(schema.pages[k]),[]).filter(f=>(f[0]+" "+f[1]).toLowerCase().includes(search.text.toLowerCase())):schema.pages[win.category]||[]
                            delegate:Rectangle{
                                id:settingRow;objectName:"field-"+key;required property var modelData;Layout.fillWidth:true;Layout.preferredHeight:Math.max(49,row.implicitHeight+10)
                                radius:9;color:fieldHover.hovered?"#202b39":"#1a232f"
                                HoverHandler{id:fieldHover}
                                property var field:settingRow.modelData
                                property string key:field[0]
                                property bool systemKey:schema.targets[key]!==undefined
                                property bool included:!systemKey||win.draft.desktopChanges[key]!==undefined
                                property var setting:systemKey?(win.draft.desktopChanges[key]??win.current[key]??field[2]):win.draft[key]

                                RowLayout{
                                    id:row;anchors.fill:parent;anchors.leftMargin:16;anchors.rightMargin:10

                                C.CheckBox{Accessible.name:"Include "+field[1];visible:systemKey;checked:included;onClicked:setField(key,checked?setting:undefined)}
                                C.Label{text:field[1];Layout.fillWidth:true;wrapMode:Text.Wrap;color:included?"#e0e8f3":win.muted}
                                Loader{
                                    enabled:included;Layout.preferredWidth:typeof field[2]==="boolean"?62:208
                                    sourceComponent:typeof field[2]==="boolean"?toggle:typeof field[2]==="number"?number:field.length>3?choice:field[2].startsWith("#")?colour:entry
                                    Component{id:toggle;C.Switch{Accessible.name:field[1];checked:setting;onClicked:setField(key,checked)}}
                                    Component{id:number;ValueBox{Accessible.name:field[1];
                                        property int factor:key==="width"?10:["AnimationDurationFactor","ElectricBorderCornerRatio"].includes(key)?100:1
                                        from:field[3][0]*factor;to:field[3][1]*factor;editable:true
                                        value:Math.round(setting*factor)
                                        textFromValue:function(v){return String(v/factor)}
                                        valueFromText:function(t){return Math.round(Number(t)*factor)}
                                        validator:DoubleValidator{locale:"C";bottom:field[3][0];top:field[3][1];decimals:2}
                                        onValueModified:setField(key,value/factor)
                                    }}
                                    Component{id:choice;Choice{
                                        Accessible.name:field[1]
                                        model:field[3].map(v=>({center:"Centre",top:"Top",bottom:"Bottom",left:"Left",right:"Right",translucent:"Translucent",opaque:"Opaque",adaptive:"Adaptive",none:"None",autohide:"Auto-hide",dodgewindows:"Dodge windows"})[v]??v)
                                        currentIndex:field[3].indexOf(setting)
                                        onActivated:setField(key,field[3][currentIndex])}}
                                    Component{id:colour;ActionButton{text:setting;onClicked:{colourKey=key;picker.selectedColor=setting;picker.open()}
                                        Rectangle{anchors.left:parent.left;anchors.leftMargin:12;anchors.verticalCenter:parent.verticalCenter;width:24;height:20;color:setting;radius:4}}}
                                    Component{id:entry;C.TextField{Accessible.name:field[1];text:setting;onTextEdited:setField(key,text)}}
                                }
                                }
                            }
                        }
                        Hint{visible:search.text.length>0&&!fields.count;text:"No matching settings. Try a shorter search."}
                        Loader{active:!search.text&&win.special.includes(win.category);Layout.fillWidth:true;sourceComponent:extras}
                    }
                }
                Rectangle{Layout.fillWidth:true;implicitHeight:1;color:"#293544"}
                Hint{text:win.running?"Working…":win.message;textFormat:Text.PlainText;wrapMode:Text.Wrap;Layout.fillWidth:true;maximumLineCount:4;elide:Text.ElideRight}
                RowLayout{spacing:9
                    C.Label{color:win.accent;Layout.fillWidth:true;elide:Text.ElideRight;text:win.dirty?"Unsaved changes":""}
                    ActionButton{text:"Save profile";highlighted:true;onClicked:win.save()}
                    ActionButton{text:"Check panels";enabled:win.saved&&!win.dirty;onClicked:call("check")}
                    ActionButton{text:"Apply panels…";enabled:win.saved&&!win.dirty;onClicked:ask("apply","Replace widgets and configured pins on all displays? A snapshot will be saved first.")}
                }
            }
    }
    Component {
        id:extras
        ColumnLayout{
            GridLayout{
                visible:win.category==="Layouts"
                Layout.fillWidth:true
                columns:width<660?2:3
                rowSpacing:12;columnSpacing:12
                Repeater{
                    model:win.category==="Layouts"?Object.keys(schema.layouts):[]
                    delegate:ActionButton{
                        id:preset
                        required property string modelData
                        readonly property var sample:Object.assign({},schema.defaults,schema.layouts[modelData])
                        text:modelData
                        Layout.fillWidth:true
                        Layout.preferredWidth:180
                        Layout.preferredHeight:146
                        contentItem:ColumnLayout{
                            spacing:6
                            Rectangle{
                                Layout.fillWidth:true;Layout.preferredHeight:76;radius:6
                                gradient:Gradient{GradientStop{position:0;color:"#34465f"}GradientStop{position:1;color:"#7187a0"}}
                                Rectangle{
                                    width:parent.width*preset.sample.width/100;height:preset.sample.height/3
                                    x:(parent.width-width)/2;y:preset.sample.edge==="top"?6:parent.height-height-6
                                    radius:preset.sample.floating?4:0;color:"#142031"
                                    Row{
                                        anchors.left:parent.left;anchors.leftMargin:5;anchors.verticalCenter:parent.verticalCenter;spacing:3
                                        Repeater{model:preset.sample.tasks==="Hidden"?1:3;Rectangle{width:5;height:5;radius:1;color:"#aecced"}}
                                    }
                                    Rectangle{anchors.centerIn:parent;visible:preset.sample.clock==="Centre";width:12;height:3;radius:1;color:"#ccd9e7"}
                                    Rectangle{anchors.verticalCenter:parent.verticalCenter;anchors.right:parent.right;anchors.rightMargin:6;width:preset.sample.clock==="Right"?21:10;height:3;radius:1;color:"#ccd9e7"}
                                }
                            }
                            C.Label{text:preset.modelData;font.weight:Font.DemiBold}
                            Hint{text:(preset.sample.edge==="top"?"Top":"Bottom")+"   ·   "+preset.sample.width+"%   ·   "+preset.sample.height+" px"}
                        }
                        onClicked:{
                            let next=Object.assign({},sample)
                            for(let f of schema.pages.Colours)next[f[0]]=draft[f[0]]
                            next.pins=draft.pins;next.desktopChanges=draft.desktopChanges
                            history=[];change(next)
                        }
                    }
                }
            }
            ColumnLayout{
                visible:win.category==="Positions"
                ActionButton{text:"Undo move";enabled:win.history.length>0;onClicked:{change(win.history[win.history.length-1]);win.history=win.history.slice(0,-1)}}
                Repeater{
                    model:win.category==="Positions"?win.groups.reduce((a,b)=>a.concat(b),[]):[]
                    delegate:RowLayout{
                        required property string modelData
                        property int areaIndex:win.groups.findIndex(g=>g.includes(modelData))
                        property int i:win.groups[areaIndex].indexOf(modelData)
                        C.Label{text:schema.names[modelData];Layout.fillWidth:true;elide:Text.ElideRight}
                        Choice{model:win.areas;currentIndex:areaIndex;onActivated:win.moveWidget(modelData,currentIndex,"")}
                        ActionButton{text:"Earlier";enabled:i>0;onClicked:win.moveWidget(modelData,areaIndex,win.groups[areaIndex][i-1])}
                        ActionButton{text:"Later";enabled:i<win.groups[areaIndex].length-1;onClicked:win.moveWidget(modelData,areaIndex,win.groups[areaIndex][i+2])}
                    }
                }
            }
            ColumnLayout{
                visible:win.category==="Pinned apps"
                Hint{Layout.fillWidth:true;wrapMode:Text.Wrap;text:win.draft.pins===null?"Your existing Plasma pins will be kept. Load them to edit the list.":"Drag to reorder pins or use the arrow buttons."}
                RowLayout{
                    ActionButton{text:"Load primary pins";onClicked:call("pins")}
                    ActionButton{text:"Start empty";onClicked:change({pins:[]})}
                    ActionButton{text:"Keep Plasma pins";onClicked:change({pins:null})}
                }
                RowLayout{
                    visible:win.draft.pins!==null
                    Choice{id:appList;model:schema.apps.map(x=>x[1]);Layout.fillWidth:true}
                    ActionButton{text:"Add app";enabled:appList.currentIndex>=0;onClicked:{
                        let id=schema.apps[appList.currentIndex][0]
                        if(!draft.pins.includes(id))change({pins:draft.pins.concat([id])})
                    }}
                }
                Repeater{
                    model:win.category==="Pinned apps"?win.draft.pins||[]:[]
                    delegate:RowLayout{
                        required property string modelData
                        required property int index
                        Layout.fillWidth:true
                        C.Label{
                            text:"⠿   "+modelData;Layout.fillWidth:true;elide:Text.ElideMiddle
                            MouseArea{
                                anchors.fill:parent;cursorShape:Qt.OpenHandCursor
                                property real origin
                                onPressed:function(m){origin=m.y}
                                onReleased:function(m){movePin(index,Math.max(0,Math.min(draft.pins.length-1,index+Math.round((m.y-origin)/parent.parent.height))))}
                            }
                        }
                        ActionButton{text:"↑";enabled:index>0;onClicked:movePin(index,index-1)}
                        ActionButton{text:"↓";enabled:index+1<draft.pins.length;onClicked:movePin(index,index+1)}
                        ActionButton{text:"Remove";onClicked:movePin(index,-1)}
                    }
                }
            }
            ColumnLayout{
                visible:win.category==="Recovery"
                Hint{text:"Check the sync service or restore a saved configuration."}
                ActionButton{text:"Check panel sync";onClicked:call("doctor")}
                ActionButton{text:"Restore panel snapshot…";onClicked:files.choose("restore")}
                ActionButton{text:"Review desktop backup…";onClicked:files.choose("reviewRestore")}
            }
            ColumnLayout{
                visible:win.category==="Updates"
                C.Label{text:"Dusk "+schema.version+" • Native releases"}
                C.CheckBox{text:"Check daily when Dusk opens";checked:win.automatic;onClicked:call("updates",checked?"on":"off")}
                ActionButton{text:"Check and download update";onClicked:call("updates")}
                ActionButton{text:"Previous build";onClicked:ask("rollback","Switch to the previous build and turn off automatic checks?")}
            }
            ColumnLayout{
                visible:win.category==="KDE modules"
                ActionButton{text:"System Settings";onClicked:call("open")}
                C.TextField{id:filter;placeholderText:"Search installed modules";Layout.fillWidth:true}
                Repeater{
                    model:win.modules.filter(x=>x.toLowerCase().includes(filter.text.toLowerCase())&&x.startsWith("kcm"))
                    delegate:ActionButton{required property string modelData;text:modelData;Layout.fillWidth:true;onClicked:call("open",modelData.split(/\s/)[0])}
                }
            }
        }
    }
}
