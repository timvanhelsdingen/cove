    // Cove trial. Only transform the icon artwork, leaving applet input geometry intact.
    property real covePointer: coveHover.point.position.x
    property bool coveFresh: false
    property bool coveActive: coveHover.hovered && coveFresh
        && coveHover.point.position.y >= floatingTranslucentItem.y
        && covePointer >= floatingTranslucentItem.x
        && covePointer < floatingTranslucentItem.x + floatingTranslucentItem.width
    Timer { id: coveReset; interval: 1450; onTriggered: root.coveFresh = false }
    function coveMoved() {
        coveFresh = true
        coveReset.restart()
    }
    onCoveActiveChanged: if (coveActive) root.coveScan()
    HoverHandler {
        id: coveHover
        enabled: root.bottomEdge && root.floating
        blocking: false
        onHoveredChanged: {
            if (hovered) root.coveMoved()
            else { coveReset.stop(); root.coveFresh = false }
        }
        onPointChanged: if (hovered) root.coveMoved()
    }
    function coveScan() {
        if (!root.bottomEdge || !root.containment) return
        function visit(n,task) {
            if (!n || !n.visible) return
            const tag = n.toString().split("(")[0]
            if (typeof n.showToolTip === "function" && typeof n.updateMainItemBindings === "function") task=n
            if (tag === "Icon" && n.width >= 32 && n.height >= 32) {
                for (let t of n.transform) if (t.objectName === "coveMagnifier") return
                const item = task || n.parent
                const effect = coveMotion.createObject(n, { picture: n, cell: item })
                if (effect) n.transform = [...n.transform, effect.zoom, effect.shift]
                return
            }
            for (let child of n.children) visit(child,task)
        }
        visit(root.containment,null)
    }
    Timer {
        interval: 400
        running: root.bottomEdge && root.coveActive
        repeat: true
        onTriggered: root.coveScan()
    }
    // Keep Plasma's native previews, window activation and close controls.
    // Decorate individual cards without changing their layout or hit targets.
    function coveCards(item) {
        if (!item) return
        if (item.submodelIndex !== undefined && item.appPid !== undefined && item.isReadyForPainting !== undefined) {
            for (let sibling of item.parent.children) {
                if (sibling.objectName === "covePreviewCard" && sibling.target === item) return
            }
            coveCard.createObject(item, {target: item})
            return
        }
        for (let child of item.children) coveCards(child)
    }
    Component {
        id: coveCard
        Rectangle {
            id: card
            required property Item target
            objectName: "covePreviewCard"
            parent: target ? target.parent : null
            visible: !!target && target.visible && target.width > 0 && target.height > 0
            x: target ? target.x : 0
            y: target ? target.y : 0
            width: target ? target.width : 0
            height: target ? target.height : 0
            z: -1
            radius: 15
            antialiasing: true
            color: cardHover.hovered ? "#385087ce" : "#10ffffff"
            border.width: 1
            border.color: cardHover.hovered ? "#a3b8d7ff" : "#28ffffff"
            HoverHandler { id: cardHover; parent: card.target; blocking: false }
            Behavior on color { ColorAnimation { duration: 110 } }
            Behavior on border.color { ColorAnimation { duration: 110 } }
            NumberAnimation on opacity { from: 0; to: 1; duration: 125 }
        }
    }
    Component {
        id: coveRise
        Translate {
            id: rise
            required property Item surface
            objectName: "covePreviewRise"
            property ParallelAnimation entrance: ParallelAnimation {
                NumberAnimation { target: rise; property: "y"; from: 9; to: 0; duration: 190; easing.type: Easing.OutCubic }
                NumberAnimation { target: rise.surface; property: "opacity"; from: 0.18; to: 1; duration: 155; easing.type: Easing.OutQuad }
            }
            function play() { entrance.restart() }
        }
    }
    function coveReveal(surface) {
        if (!surface) return
        let lift = null
        for (let t of surface.transform)
            if (t.objectName === "covePreviewRise") lift = t
        if (!lift) {
            lift = coveRise.createObject(surface, {surface: surface})
            if (!lift) return
            surface.transform = [...surface.transform, lift]
        }
        lift.play()
        coveCards(surface)
    }
    Component {
        id: covePreviewPointer
        HoverHandler { blocking: false; margin: 5 }
    }
    Component {
        id: coveMotion
        QtObject {
            id: motion
            required property Item picture
            required property Item cell
            readonly property bool grouped: !!cell && cell.childCount > 1 && cell.isWindow === true
                                              && typeof cell.showToolTip === "function"
            property Timer quickPreview: Timer {
                interval: 330
                running: motion.grouped && root.coveActive && motion.cell.containsMouse
                         && motion.cell.active && !motion.cell.toolTipOpen
                onTriggered: {
                    const task = motion.cell
                    if (!task || !task.containsMouse || !task.active || task.toolTipOpen
                            || task.inPopup || task.tasksRoot?.dragSource || task.contextMenu) return
                    task.updateMainItemBindings()
                    task.showToolTip()
                }
            }
            property Timer stylePreview: Timer {
                interval: 95
                running: motion.grouped && motion.cell.toolTipOpen
                repeat: true
                onTriggered: {
                    const tip = motion.cell?.mainItem
                    if (tip && tip.isGroup && tip.parentTask === motion.cell && tip.item)
                        root.coveCards(tip.item)
                }
            }
            readonly property Item preview: {
                if (!grouped || !cell.toolTipOpen) return null
                const tip = cell.mainItem
                return tip && tip.isGroup && tip.parentTask === cell ? tip.item : null
            }
            property QtObject previewHover: null
            onPreviewChanged: {
                if (previewHover) previewHover.destroy()
                previewHover = null
                if (preview) {
                    previewHover = covePreviewPointer.createObject(preview)
                    root.coveReveal(preview)
                }
            }
            property Timer dismissPreview: Timer {
                interval: 245
                running: !!motion.preview && (!motion.cell.containsMouse || !coveHover.hovered)
                         && !motion.previewHover?.hovered && !motion.cell.tasksRoot?.toolTipOpenedByClick
                onTriggered: {
                    const task = motion.cell
                    if (!task || !motion.preview || motion.previewHover?.hovered ||
                            (task.containsMouse && coveHover.hovered) || task.tasksRoot?.toolTipOpenedByClick) return
                    const tip = task.mainItem
                    if (tip.parentTask !== task || !tip.visible || (task.tasksRoot?.toolTipAreaItem && task.tasksRoot.toolTipAreaItem !== task)) return
                    const popup = tip.Window.window
                    if (popup && popup.visualParent && popup.visualParent !== task) return
                    task.hideImmediately()
                }
            }
            readonly property real distance: {
                if (!root.coveActive || !cell || !picture) return 9
                const p = cell.mapToItem(root, cell.width/2, 0)
                return (p.x-root.covePointer)/Math.max(58,cell.width)
            }
            property real amount: root.coveActive ? Math.exp(-1.12*distance*distance) : 0
            property real spread: root.coveActive ? 19*distance*Math.exp(-0.49*distance*distance) : 0
            Behavior on amount { NumberAnimation { duration: 125; easing.type: Easing.OutCubic } }
            Behavior on spread { NumberAnimation { duration: 125; easing.type: Easing.OutCubic } }
            property Scale zoom: Scale {
                objectName: "coveMagnifier"
                origin.x: motion.picture ? motion.picture.width/2 : 0
                origin.y: motion.picture ? motion.picture.height/2 : 0
                xScale: 1 + 0.48*motion.amount
                yScale: xScale
            }
            property Translate shift: Translate {
                x: motion.spread
                y: -21*motion.amount
            }
        }
    }
}
