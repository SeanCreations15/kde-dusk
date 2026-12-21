import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtQuick.Dialogs as D
import org.kde.kirigami as K

K.ApplicationWindow {
    id: win
    width: testing?1110:Math.min(Screen.width,1110); height: testing?820:Math.min(Screen.height,820); minimumWidth: 860; minimumHeight: 610
    visible: true
    palette.window: "#181f27"
    palette.windowText: "#e2eaf3"
    palette.base: "#131a21"
    palette.text: "#e2eaf3"
    palette.button: "#2c3947"
    palette.buttonText: "#e2eaf3"
    palette.highlight: "#415970"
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
        height:34
        width:Math.max(40,caption.implicitWidth+18)
        radius:6
        color:win.moving===modelData?"#476783":"#273748"
        border.color:win.before===modelData&&win.focusZone===zone?"#b9e2ff":"#46617a"
        C.Label{id:caption;anchors.centerIn:parent;color:"#edf4fb";text:tile.modelData==="clock"?"21:48":schema.names[tile.modelData]}
        MouseArea {
            id:handle;anchors.fill:parent;cursorShape:pressed?Qt.ClosedHandCursor:Qt.OpenHandCursor
            property real sy
            onPressed:function(m){sy=m.y;win.selected=tile.modelData;win.moving=tile.modelData}
            onPositionChanged:function(m){
                if(!pressed)return
                let point=mapToItem(bar,m.x,m.y)
                let z=point.x<0||point.x>=bar.width||point.y<0||point.y>=bar.height?-1:Math.floor(point.x*3/bar.width)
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
    pageStack.initialPage:K.Page{
        title:"Dusk   /   "+win.category
        RowLayout{
            anchors.fill:parent;spacing:18
            ColumnLayout{
                Layout.preferredWidth:195;Layout.maximumWidth:205
                C.TextField{id:search;placeholderText:"Find settings";Layout.fillWidth:true}
                ListView{
                    Layout.fillHeight:true;Layout.fillWidth:true;clip:true
                    model:["Layouts","Positions","Pinned apps"].concat(schema.categories,["KDE modules","Recovery","Updates"])
                    delegate:C.ItemDelegate{
                        required property string modelData
                        width:ListView.view.width;text:modelData.replace("&","&&");highlighted:win.category===modelData
                        onClicked:{search.clear();win.category=modelData;if(modelData==="KDE modules")call("modules")}
                    }
                    C.ScrollBar.vertical:C.ScrollBar{}
                }
                RowLayout{
                    C.Button{text:"Import";onClicked:files.choose("import")}
                    C.Button{text:"Export";onClicked:files.choose("export")}
                }
                C.Button{text:"Reset to Dusk";onClicked:ask("reset","Reset the entire draft to Dusk defaults?")}
            }
            ColumnLayout{
                Layout.fillWidth:true;Layout.fillHeight:true
                enabled:!win.running
                RowLayout{
                    C.ComboBox{id:display;model:win.monitors.length?win.monitors.map(m=>m.name+" · "+Math.round(m.scale*100)+"%"):["Qt display"];Layout.preferredWidth:175}
                    C.Button{text:"Refresh";onClicked:call("screens")}
                    C.CheckBox{text:"Auto";checked:!win.overrides[win.monitor.name];onClicked:{
                        let overrides=Object.assign({},win.overrides)
                        if(checked)delete overrides[win.monitor.name];else overrides[win.monitor.name]=win.scaling
                        win.overrides=overrides
                    }}
                    C.SpinBox{from:25;to:800;editable:true;enabled:!!win.overrides[win.monitor.name];value:Math.round(win.scaling)
                        onValueModified:{let o=Object.assign({},win.overrides);o[win.monitor.name]=value;win.overrides=o}}
                    C.Label{text:"%   ·   "+Math.round(win.logical*win.draft.width/100)+" × "+win.draft.height+" logical px"}
                }
                Rectangle{
                    id:bar;Layout.fillWidth:true;Layout.preferredHeight:104;radius:12;clip:true
                    gradient:Gradient{GradientStop{position:0;color:win.draft.Focus}GradientStop{position:1;color:win.draft.View}}
                    Rectangle{
                        width:parent.width*win.draft.width/100;height:Math.min(90,win.draft.height)
                        x:(win.draft.alignment==="left"?0:win.draft.alignment==="right"?parent.width-width:(parent.width-width)/2)+(win.draft.alignment==="right"?-1:1)*parent.width*win.draft.offset/win.logical
                        y:win.draft.edge==="top"?7:parent.height-height-7
                        radius:win.draft.floating?9:0;color:win.draft.Window;opacity:win.draft.opacity==="opaque"?1:0.8
                    }
                    Repeater{
                        id:zoneRows;model:3
                        delegate:Rectangle{
                            id:column
                            required property int index
                            property alias holder:items
                            width:bar.width/3;height:bar.height;x:index*width;clip:true
                            color:win.focusZone===index?"#604877a1":"transparent"
                            border.color:win.focusZone===index?"#b2e1ff":"transparent"
                            Row{
                                id:items;spacing:4
                                scale:Math.min(1,(column.width-10)/Math.max(1,implicitWidth))
                                anchors.horizontalCenter:parent.horizontalCenter
                                y:win.draft.edge==="top"?11:bar.height-45
                                Repeater{model:win.groups[column.index];delegate:Tile{zone:column.index}}
                            }
                            C.Label {x:12;y:win.draft.edge==="top"?68:12;color:"#ffffff";text:win.areas[column.index]+(win.focusZone===column.index?(win.before?" · Before "+schema.names[win.before]:" · Drop here"):"")}
                        }
                    }
                }
                C.Label{text:"Drag widgets across the three zones. Display scaling only affects the preview.";wrapMode:Text.Wrap;Layout.fillWidth:true}
                C.ScrollView{
                    Layout.fillHeight:true;Layout.fillWidth:true;contentWidth:availableWidth
                    ColumnLayout{
                        width:parent.width;spacing:6
                        RowLayout{
                            visible:win.desktop||search.text.length>0
                            C.Button{text:"Read page";visible:win.desktop;onClicked:call("read",win.category)}
                            C.Button{text:"Clear selection";onClicked:change({desktopChanges:{}})}
                            C.Button{text:"Review desktop ("+Object.keys(win.draft.desktopChanges).length+")";onClicked:call("review")}
                        }
                        Flow{
                            visible:win.category==="Colours"&&!search.text;Layout.fillWidth:true;spacing:6
                            Repeater{model:Object.keys(schema.palettes);delegate:C.Button{
                                required property string modelData;text:modelData;onClicked:{
                                    let colors={};for(let f of schema.pages.Colours)colors[f[0]]=f[2]
                                    change(Object.assign(colors,schema.palettes[modelData]))
                                }}}
                            C.Button{text:"Activate colours";onClicked:ask("colours","Apply these colours across KDE?")}
                        }
                        Repeater{
                            model:search.text?schema.categories.reduce((a,k)=>a.concat(schema.pages[k]),[]).filter(f=>(f[0]+" "+f[1]).toLowerCase().includes(search.text.toLowerCase())):schema.pages[win.category]||[]
                            delegate:RowLayout{
                                required property var modelData
                                property var field:modelData
                                property string key:field[0]
                                property bool systemKey:schema.targets[key]!==undefined
                                property bool included:!systemKey||win.draft.desktopChanges[key]!==undefined
                                property var setting:systemKey?(win.draft.desktopChanges[key]??win.current[key]??field[2]):win.draft[key]
                                Layout.fillWidth:true;Layout.preferredHeight:44
                                C.CheckBox{visible:systemKey;checked:included;onClicked:setField(key,checked?setting:undefined)}
                                C.Label{text:field[1];Layout.fillWidth:true;elide:Text.ElideRight}
                                Loader{
                                    enabled:included;Layout.preferredWidth:220
                                    sourceComponent:typeof field[2]==="boolean"?toggle:typeof field[2]==="number"?number:field.length>3?choice:field[2].startsWith("#")?colour:entry
                                    Component{id:toggle;C.Switch{checked:setting;onClicked:setField(key,checked)}}
                                    Component{id:number;C.SpinBox{
                                        property int factor:key==="width"?10:["AnimationDurationFactor","ElectricBorderCornerRatio"].includes(key)?100:1
                                        from:field[3][0]*factor;to:field[3][1]*factor;editable:true
                                        value:Math.round(setting*factor)
                                        textFromValue:function(v){return String(v/factor)}
                                        valueFromText:function(t){return Math.round(Number(t)*factor)}
                                        validator:DoubleValidator{locale:"C";bottom:field[3][0];top:field[3][1];decimals:2}
                                        onValueModified:setField(key,value/factor)
                                    }}
                                    Component{id:choice;C.ComboBox{model:field[3];currentIndex:field[3].indexOf(setting);onActivated:setField(key,currentText)}}
                                    Component{id:colour;C.Button{text:setting;onClicked:{colourKey=key;picker.selectedColor=setting;picker.open()}
                                        Rectangle{anchors.left:parent.left;anchors.leftMargin:12;anchors.verticalCenter:parent.verticalCenter;width:24;height:20;color:setting;radius:4}}}
                                    Component{id:entry;C.TextField{text:setting;onTextEdited:setField(key,text)}}
                                }
                            }
                        }
                        Loader{active:!search.text&&win.special.includes(win.category);Layout.fillWidth:true;sourceComponent:extras}
                    }
                }
                C.Label{text:win.running?"Working…":win.message;textFormat:Text.PlainText;wrapMode:Text.Wrap;Layout.fillWidth:true;maximumLineCount:4;elide:Text.ElideRight}
                RowLayout{
                    C.Label{Layout.fillWidth:true;text:win.dirty?"Unsaved changes":""}
                    C.Button{text:"Save profile";highlighted:true;onClicked:win.save()}
                    C.Button{text:"Check panels";enabled:win.saved&&!win.dirty;onClicked:call("check")}
                    C.Button{text:"Apply panels…";enabled:win.saved&&!win.dirty;onClicked:ask("apply","Replace widgets and configured pins on all displays? A snapshot will be saved first.")}
                }
            }
        }
    }
    Component {
        id:extras
        ColumnLayout{
            Repeater{
                model:win.category==="Layouts"?Object.keys(schema.layouts):[]
                delegate:C.Button{
                    required property string modelData
                    text:modelData;Layout.fillWidth:true
                    onClicked:{
                        let next=Object.assign({},schema.defaults,schema.layouts[modelData])
                        for(let f of schema.pages.Colours)next[f[0]]=draft[f[0]]
                        next.pins=draft.pins;next.desktopChanges=draft.desktopChanges
                        history=[];change(next)
                    }
                }
            }
            ColumnLayout{
                visible:win.category==="Positions"
                C.Button{text:"Undo move";enabled:win.history.length>0;onClicked:{change(win.history[win.history.length-1]);win.history=win.history.slice(0,-1)}}
                Repeater{
                    model:win.category==="Positions"?win.groups.reduce((a,b)=>a.concat(b),[]):[]
                    delegate:RowLayout{
                        required property string modelData
                        property int areaIndex:win.groups.findIndex(g=>g.includes(modelData))
                        property int i:win.groups[areaIndex].indexOf(modelData)
                        C.Label{text:schema.names[modelData];Layout.fillWidth:true}
                        C.ComboBox{model:win.areas;currentIndex:areaIndex;onActivated:win.moveWidget(modelData,currentIndex,"")}
                        C.Button{text:"Earlier";enabled:i>0;onClicked:win.moveWidget(modelData,areaIndex,win.groups[areaIndex][i-1])}
                        C.Button{text:"Later";enabled:i<win.groups[areaIndex].length-1;onClicked:win.moveWidget(modelData,areaIndex,win.groups[areaIndex][i+2])}
                    }
                }
            }
            ColumnLayout{
                visible:win.category==="Pinned apps"
                RowLayout{
                    C.Button{text:"Load primary pins";onClicked:call("pins")}
                    C.Button{text:"Start empty";onClicked:change({pins:[]})}
                    C.Button{text:"Keep Plasma pins";onClicked:change({pins:null})}
                }
                RowLayout{
                    visible:win.draft.pins!==null
                    C.ComboBox{id:appList;model:schema.apps.map(x=>x[1]);Layout.fillWidth:true}
                    C.Button{text:"Add app";enabled:appList.currentIndex>=0;onClicked:{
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
                            text:"⠿   "+modelData;Layout.fillWidth:true
                            MouseArea{
                                anchors.fill:parent;cursorShape:Qt.OpenHandCursor
                                property real origin
                                onPressed:function(m){origin=m.y}
                                onReleased:function(m){movePin(index,Math.max(0,Math.min(draft.pins.length-1,index+Math.round((m.y-origin)/parent.parent.height))))}
                            }
                        }
                        C.Button{text:"↑";enabled:index>0;onClicked:movePin(index,index-1)}
                        C.Button{text:"↓";enabled:index+1<draft.pins.length;onClicked:movePin(index,index+1)}
                        C.Button{text:"Remove";onClicked:movePin(index,-1)}
                    }
                }
            }
            ColumnLayout{
                visible:win.category==="Recovery"
                C.Button{text:"Check panel sync";onClicked:call("doctor")}
                C.Button{text:"Restore panel snapshot…";onClicked:files.choose("restore")}
                C.Button{text:"Review desktop backup…";onClicked:files.choose("reviewRestore")}
            }
            ColumnLayout{
                visible:win.category==="Updates"
                C.Label{text:"Dusk "+schema.version+" • Native releases"}
                C.CheckBox{text:"Check daily when Dusk opens";checked:win.automatic;onClicked:call("updates",checked?"on":"off")}
                C.Button{text:"Check and download update";onClicked:call("updates")}
                C.Button{text:"Previous build";onClicked:ask("rollback","Switch to the previous build and turn off automatic checks?")}
            }
            ColumnLayout{
                visible:win.category==="KDE modules"
                C.Button{text:"System Settings";onClicked:call("open")}
                C.TextField{id:filter;placeholderText:"Search installed modules";Layout.fillWidth:true}
                Repeater{
                    model:win.modules.filter(x=>x.toLowerCase().includes(filter.text.toLowerCase())&&x.startsWith("kcm"))
                    delegate:C.Button{required property string modelData;text:modelData;Layout.fillWidth:true;onClicked:call("open",modelData.split(/\s/)[0])}
                }
            }
        }
    }
}
