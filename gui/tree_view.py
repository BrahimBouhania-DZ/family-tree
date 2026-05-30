from PyQt6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsRectItem, QGraphicsTextItem, QGraphicsLineItem
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPainterPath
from PyQt6.QtCore import Qt, QRectF, pyqtSignal
import database
import crud

class PersonNode(QGraphicsItem):
    def __init__(self, person_data):
        super().__init__()
        self.person = person_data
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.width = 200
        self.height = 70
        self.color = QColor("#89B4FA") if self.person['gender'] == 'male' else QColor("#F5C2E7")
        self.avatar_pixmap = None
        
        if self.person.get('avatar'):
            import os
            from PyQt6.QtGui import QPixmap
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            avatar_path = os.path.join(base_dir, self.person['avatar'])
            if os.path.exists(avatar_path):
                self.avatar_pixmap = QPixmap(avatar_path)

    def boundingRect(self):
        return QRectF(0, 0, self.width, self.height)

    def paint(self, painter, option, widget):
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width, self.height, 8, 8)
        
        painter.setPen(Qt.PenStyle.NoPen)
        if self.isSelected():
            painter.setBrush(QColor("#A6E3A1"))
        else:
            painter.setBrush(self.color)
            
        painter.drawPath(path)
        
        painter.setPen(QColor("#11111B"))
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        name = f"{self.person['first_name']} {self.person['last_name']}"
        painter.drawText(QRectF(0, 15, 140, 20), Qt.AlignmentFlag.AlignCenter, name)
        
        painter.setFont(QFont("Segoe UI", 8))
        details = ""
        if self.person.get('birth_date'):
            details += str(self.person['birth_date'])
        if self.person.get('death_date'):
            details += f" - {self.person['death_date']}"
        painter.drawText(QRectF(0, 35, 140, 20), Qt.AlignmentFlag.AlignCenter, details)

        # Draw Avatar
        avatar_size = 50
        avatar_x = self.width - 10 - avatar_size
        avatar_y = 10
        
        avatar_path = QPainterPath()
        avatar_path.addEllipse(QRectF(avatar_x, avatar_y, avatar_size, avatar_size))
        
        painter.setPen(QPen(QColor("#FFFFFF"), 2))
        if self.avatar_pixmap and not self.avatar_pixmap.isNull():
            painter.save()
            painter.setClipPath(avatar_path)
            scaled_pixmap = self.avatar_pixmap.scaled(
                avatar_size, avatar_size, 
                Qt.AspectRatioMode.KeepAspectRatioByExpanding, 
                Qt.TransformationMode.SmoothTransformation
            )
            px_x = avatar_x + (avatar_size - scaled_pixmap.width()) / 2
            px_y = avatar_y + (avatar_size - scaled_pixmap.height()) / 2
            painter.drawPixmap(int(px_x), int(px_y), scaled_pixmap)
            painter.restore()
            painter.drawPath(avatar_path)
        else:
            painter.setBrush(QColor("#CDD6F4"))
            painter.drawPath(avatar_path)


class RelationshipEdge(QGraphicsLineItem):
    def __init__(self, source_node, target_node, rel_type):
        super().__init__()
        self.source = source_node
        self.target = target_node
        self.rel_type = rel_type
        self.setZValue(-1)
        self.update_position()

    def update_position(self):
        line_pen = QPen(QColor("#585B70"), 2)
        if self.rel_type == "spouse":
            line_pen.setStyle(Qt.PenStyle.DashLine)
            line_pen.setColor(QColor("#F38BA8"))
            
        self.setPen(line_pen)
        
        # Draw from center to center
        s_rect = self.source.boundingRect()
        t_rect = self.target.boundingRect()
        
        s_pos = self.source.pos() + s_rect.center()
        t_pos = self.target.pos() + t_rect.center()
        
        self.setLine(s_pos.x(), s_pos.y(), t_pos.x(), t_pos.y())


class FamilyTreeGraphicsView(QGraphicsView):
    person_selected = pyqtSignal(dict) # Emit person data dictionary

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        
        self.nodes = {}
        self.edges = []
        self.current_tree_id = None
        
        self.scene.selectionChanged.connect(self.handle_selection)

    def handle_selection(self):
        selected_items = self.scene.selectedItems()
        for item in selected_items:
            if isinstance(item, PersonNode):
                self.person_selected.emit(item.person)
                return

    def wheelEvent(self, event):
        zoom_in_factor = 1.15
        zoom_out_factor = 1 / zoom_in_factor
        if event.angleDelta().y() > 0:
            self.scale(zoom_in_factor, zoom_in_factor)
        else:
            self.scale(zoom_out_factor, zoom_out_factor)

    def load_tree(self, tree_id):
        self.scene.clear()
        self.nodes.clear()
        self.edges.clear()
        self.current_tree_id = tree_id
        
        with database.SessionLocal() as db:
            graph_data = crud.get_family_tree_graph(db, tree_id)
            if not graph_data:
                return
                
        # Basic auto-layout (grid based placeholder)
        # In a real app, you'd use a hierarchical layout algorithm like Reingold-Tilford.
        # Here we just place them in a rough grid for demonstration.
        cols = 5
        x_spacing = 200
        y_spacing = 150
        
        for i, node_data in enumerate(graph_data['nodes']):
            node = PersonNode(node_data)
            
            # Simple grid placement
            row = i // cols
            col = i % cols
            node.setPos(col * x_spacing, row * y_spacing)
            
            self.scene.addItem(node)
            self.nodes[node_data['id']] = node
            
        # Draw edges
        for edge_data in graph_data['edges']:
            s_id = edge_data['source']
            t_id = edge_data['target']
            
            if s_id in self.nodes and t_id in self.nodes:
                s_node = self.nodes[s_id]
                t_node = self.nodes[t_id]
                edge = RelationshipEdge(s_node, t_node, edge_data['type'])
                self.scene.addItem(edge)
                self.edges.append(edge)
                
    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        # Update edges while dragging nodes
        for edge in self.edges:
            edge.update_position()
