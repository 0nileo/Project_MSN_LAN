from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import QColor, QDrag
from PySide6.QtWidgets import (
    QInputDialog,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
)

LOGIN = Qt.ItemDataRole.UserRole
GROUP = LOGIN + 1


class GroupList(QListWidget):
    edit = Signal(dict)
    refresh = Signal()

    def __init__(self):
        super().__init__()
        self.groups = []
        self.collapsed = set()
        self.busy = True
        self.generation = 0
        self.dragged = None
        self.menu = QMenu(self)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDropMode.DragDrop)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.context_menu)
        self.itemClicked.connect(self.toggle)

    def reset_groups(self):
        self.generation += 1
        self.menu.close()
        self.dragged = None
        self.groups.clear()
        self.collapsed.clear()
        self.clear()
        self.busy = True

    def loaded(self, groups):
        self.groups = groups
        self.collapsed.intersection_update({None, *(g["id"] for g in groups)})
        self.busy = False
        self.refresh.emit()

    def submit(self, action, **fields):
        if not self.busy:
            self.busy = True
            self.edit.emit({"action": action, **fields})

    def toggle(self, item):
        if item.data(LOGIN) is None:
            self.collapsed.symmetric_difference_update([item.data(GROUP)])
            self.refresh.emit()

    def populate(self, contacts, presence):
        old = self.currentItem()
        selected = (old.data(GROUP), old.data(LOGIN)) if old else None
        self.clear()
        assigned = {login for g in self.groups for login in g["members"]}
        other = [name for name in contacts if name not in assigned]
        sections = [*self.groups, {"id": None, "name": "Sin agrupar", "members": other}]
        for section in sections:
            gid = section["id"]
            members = set(section["members"])
            names = [name for name in contacts if name in members]
            if self.groups:
                folded = gid in self.collapsed
                arrow = "▸" if folded else "▾"
                online = sum(name in presence for name in names)
                heading = QListWidgetItem(
                    f"{arrow}  {section['name']}   ({online}/{len(names)})", self
                )
                heading.setData(GROUP, gid)
                heading.setBackground(QColor("#d6eaff"))
                heading.setForeground(QColor("#15487e"))
                heading.setFlags(heading.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
                font = heading.font()
                font.setBold(True)
                heading.setFont(font)
                if selected == (gid, None):
                    self.setCurrentItem(heading)
                if folded:
                    continue
            for login in names:
                icon, text = contacts[login]
                row = QListWidgetItem(icon, text, self)
                row.setData(LOGIN, login)
                row.setData(GROUP, gid)
                if selected == (gid, login):
                    self.setCurrentItem(row)

    def ask_name(self, group=None):
        generation = self.generation
        name, ok = QInputDialog.getText(
            self,
            "Renombrar grupo" if group else "Crear grupo",
            "Nombre del grupo (hasta 64 caracteres)",
            text=group["name"] if group else "",
        )
        if ok and generation == self.generation:
            if group:
                self.submit("rename", group=group["id"], name=name)
            else:
                self.submit("create", name=name)

    def delete_group(self, gid):
        generation = self.generation
        answer = QMessageBox.question(
            self,
            "Eliminar grupo",
            "¿Eliminar este grupo? Los contactos se conservan.",
            defaultButton=QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes and generation == self.generation:
            self.submit("delete", group=gid)

    def context_menu(self, point):
        self.setCurrentItem(self.itemAt(point))
        self.show_menu(self.viewport().mapToGlobal(point))

    def show_menu(self, point):
        if self.busy:
            return
        item = self.currentItem()
        login = item.data(LOGIN) if item else None
        gid = item.data(GROUP) if item else None
        self.menu.clear()
        self.menu.addAction("Crear grupo…", lambda: self.ask_name())
        for index, group in enumerate(self.groups):
            target = group["id"]
            if login:
                member = login in group["members"]
                title = ("Quitar de " if member else "Agregar a ") + group[
                    "name"
                ].replace("&", "&&")
                self.menu.addAction(
                    title,
                    lambda checked=False, t=target, m=member: self.submit(
                        "remove" if m else "add", login=login, group=t
                    ),
                )
            elif target == gid:
                self.menu.addAction(
                    "Renombrar…", lambda checked=False, g=group: self.ask_name(g)
                )
                if index:
                    self.menu.addAction("Subir", lambda: self.submit("up", group=gid))
                if index + 1 < len(self.groups):
                    self.menu.addAction("Bajar", lambda: self.submit("down", group=gid))
                self.menu.addAction("Eliminar…", lambda: self.delete_group(gid))
        self.menu.popup(point)

    def startDrag(self, actions):
        item = self.currentItem()
        if self.busy or not item or not item.data(LOGIN):
            return
        self.dragged = (item.data(LOGIN), item.data(GROUP))
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-msn-contact", b"contact")
        drag.setMimeData(mime)
        drag.setPixmap(item.icon().pixmap(32, 32))
        drag.exec(Qt.DropAction.CopyAction)
        self.dragged = None
        drag.deleteLater()

    def dragEnterEvent(self, event):
        if event.source() is self and self.dragged:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event):
        point = event.position().toPoint()
        item = self.itemAt(point)
        if event.source() is not self or not self.dragged or not item or self.busy:
            event.ignore()
            return
        login, source = self.dragged
        target = item.data(GROUP)
        if target is None or target == source:
            event.ignore()
            return
        event.acceptProposedAction()
        self.offer_drop(login, source, target, self.viewport().mapToGlobal(point))

    def offer_drop(self, login, source, target, point):
        self.menu.clear()
        self.menu.addAction(
            "Agregar y conservar los demás grupos",
            lambda: self.submit("add", login=login, group=target),
        )
        if source is not None:
            self.menu.addAction(
                "Mover desde el grupo de origen",
                lambda: self.submit("move", login=login, source=source, group=target),
            )
        self.menu.addAction("Cancelar")
        self.menu.popup(point)
