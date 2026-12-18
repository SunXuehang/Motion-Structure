"""Fixed-60-degree screen accessory DRAFT; existing parts are read-only inputs."""
from pathlib import Path
import hashlib
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.Geom import Geom_BezierCurve
from OCP.collections import Array1_gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_SOLID
from OCP.gp import gp_Ax1, gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from bracket import rtk_geometry as h
# Keep the screen draft reproducible without unpublished UWB modules.
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Iterator

BASE_Z_BOARD = 56.1522
PIVOT = (0., 33., 70.1522)


def round_edges(shape, radius, *, vertical=False):
    fillet = BRepFilletAPI_MakeFillet(shape)
    edges = TopExp_Explorer(shape, TopAbs_EDGE)
    added = 0
    while edges.More():
        edge = TopoDS.Edge(edges.Current())
        size = h.bounds(edge)['size']
        match = size[2] > 1e-4 and size[0] < 1e-4 and size[1] < 1e-4 if vertical else size[2] < 1e-4
        if match:
            fillet.Add(radius, edge)
            added += 1
        edges.Next()
    assert added
    fillet.Build()
    assert fillet.IsDone(), 'edge rounding failed'
    return fillet.Shape()


def box(x, y, z, dx, dy, dz):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), dx, dy, dz).Shape()


def cylinder(radius, height, x, y, z, direction=(0, 0, 1)):
    return BRepPrimAPI_MakeCylinder(
        gp_Ax2(gp_Pnt(x, y, z), gp_Dir(*direction)), radius, height).Shape()


def boolean(operation, a, b):
    result = operation(a, b)
    result.Build()
    if not result.IsDone():
        raise RuntimeError(f'{operation.__name__} failed')
    result.SimplifyResult(True, True)
    return result.Shape()


def overlap(a, b):
    return abs(solid_volume(boolean(BRepAlgoAPI_Common, a, b)))


def solid_volume(shape):
    """Adaptive integration avoids STEP-converted spline quadrature drift."""
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, 1e-9, True, False)
    return props.Mass()


def clearance(a, b):
    distance = BRepExtrema_DistShapeShape(a, b)
    distance.Perform()
    if not distance.IsDone():
        raise RuntimeError('Distance computation failed')
    return distance.Value()


def children(shape):
    iterator, values = TopoDS_Iterator(shape), []
    while iterator.More():
        values.append(iterator.Value())
        iterator.Next()
    return values


def move(shape, dx=0., dy=0., dz=0.):
    transform = gp_Trsf()
    transform.SetValues(1, 0, 0, dx, 0, 1, 0, dy, 0, 0, 1, dz)
    return BRepBuilderAPI_Transform(shape, transform, True).Shape()


def tilted(shape, angle):
    transform = gp_Trsf()
    transform.SetRotation(gp_Ax1(gp_Pnt(*PIVOT), gp_Dir(1, 0, 0)), math.radians(-angle))
    return BRepBuilderAPI_Transform(shape, transform, True).Shape()


def meshes(shapes):
    result = []
    for shape in shapes:
        v, t, _ = h.mesh(shape, deflection=.22, angular=.24)
        result.append((v, t))
    return result

ANGLE = 60.0
WIDTH, HEIGHT, DEPTH, MASS = 164.0, 101.0, 8.0, 200.0
CENTER_Y, LOWER_Z = -82.0, 16.0
BASE_TOP = BASE_Z_BOARD+4
BASE_T = 4.0
SCREEN_PITCH = 74.0
SLOT_WIDTH, SLOT_LENGTH = 4.5, 7.0
MOUNT_HOLES = [(x, y) for x in [-59., 59.] for y in [-35., -25.]]
FRONT_END = -10.5
TRACK_WIDTH, TRACK_LENGTH, TRACK_CENTER_Y = 3.6, 25.0, -26.0
SLIDE_MIN, SLIDE_MAX = -10.0, 2.0
A = math.radians(ANGLE)
C, S = math.cos(A), math.sin(A)
CENTER_Z = LOWER_Z+HEIGHT/2*S
REAR_END = CENTER_Y+6


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def panel_point(u, v, w):
    return np.array([u, CENTER_Y+C*v-S*w, CENTER_Z+S*v+C*w])


def panel_placed(shape):
    tr = gp_Trsf()
    tr.SetValues(1, 0, 0, 0, 0, C, -S, CENTER_Y, 0, S, C, CENTER_Z)
    return BRepBuilderAPI_Transform(shape, tr, True).Shape()


def fused(items):
    result = items[0]
    for item in items[1:]:
        result = boolean(BRepAlgoAPI_Fuse, result, item)
    return result


def slot(u):
    r = SLOT_WIDTH/2
    d = (SLOT_LENGTH-SLOT_WIDTH)/2
    return fused([box(u-d, -r, -6, 2*d, 2*r, 8),
                  cylinder(r, 8, u-d, 0, -6), cylinder(r, 8, u+d, 0, -6)])


def mounting_track(x):
    r=TRACK_WIDTH/2
    half=(TRACK_LENGTH-TRACK_WIDTH)/2
    low,high=TRACK_CENTER_Y-half,TRACK_CENTER_Y+half
    return fused([box(x-r,low,BASE_TOP-1,2*r,high-low,BASE_T+2),
                  cylinder(r,BASE_T+2,x,low,BASE_TOP-1),
                  cylinder(r,BASE_T+2,x,high,BASE_TOP-1)])


def web(x):
    polygon = BRepBuilderAPI_MakePolygon()
    top = panel_point(0, 23, -3)
    # The upper edge follows the user's diagonal trim down to the foot.
    for y, z in [(-20, BASE_TOP+BASE_T), (top[1], top[2]), (REAR_END, BASE_TOP+BASE_T)]:
        polygon.Add(gp_Pnt(x, y, z))
    polygon.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire()).Face(), gp_Vec(2.5, 0, 0)).Shape()


def make_accessory():
    plate = round_edges(box(-66, -23, -5, 132, 46, 5), 4, vertical=True)
    plate = round_edges(plate, .6)
    for u in [-SCREEN_PITCH/2, SCREEN_PITCH/2]:
        plate = boolean(BRepAlgoAPI_Cut, plate, slot(u))
    # Open above and below the M4 crossbar; cables can be laid in from an edge.
    for v in [-30, 10]:
        plate = boolean(BRepAlgoAPI_Cut, plate, box(-49, v, -6, 98, 20, 7))
    feet = [round_edges(box(x, REAR_END, BASE_TOP, 14, FRONT_END-REAR_END, BASE_T), 2, vertical=True) for x in [-66, 52]]
    accessory = fused([panel_placed(plate)]+feet+[web(-54.5), web(52)])
    for x in [-59,59]:
        accessory=boolean(BRepAlgoAPI_Cut,accessory,mounting_track(x))
    assert BRepCheck_Analyzer(accessory).IsValid()
    assert h.count(accessory, TopAbs_SOLID) == 1
    return accessory


def cable_references(sensor):
    """Planning envelopes, not connector or cable manufacturer CAD."""
    top_access = panel_placed(box(-20, HEIGHT/2, -3, 40, 30, 14))
    top_plug = panel_placed(box(-7, HEIGHT/2, -1, 14, 15, 10))
    board_access = box(19, -74, 12, 30, 35, 15)
    vertices, _, _ = h.mesh(sensor, deflection=.15, angular=.2)
    rear = vertices[vertices[:,1] < -40]
    assert len(rear)
    low, high = rear.min(axis=0), rear.max(axis=0)
    radar_plug = box(low[0]-2, low[1]-10, low[2]-2,
                     high[0]-low[0]+4, 10, high[2]-low[2]+4)

    start = panel_point(0, HEIGHT/2, DEPTH/2)
    tip = panel_point(0, HEIGHT/2+15, DEPTH/2)
    down = panel_point(30, 60, -8)
    window = panel_point(30, 15, -9)
    before_window = panel_point(30, 26, -5.5)
    elbow = np.array([33., CENTER_Y+7, 40.5])
    near_board = np.array([33., CENTER_Y+27, 20.5])
    port = np.array([33., -39., 20.5])
    curves = [
        [tip, panel_point(0, HEIGHT/2+40, DEPTH/2), panel_point(30, 85, -8), down],
        [down, panel_point(30, 45, -8), before_window, window],
        [window, window+.65*(window-before_window), np.array([33.,elbow[1],60.5]), elbow],
        [elbow, np.array([33.,elbow[1],29.454305]), np.array([33.,near_board[1]-11.045695,20.5]), near_board],
    ]
    spine = BRepBuilderAPI_MakeWire()
    # The connector occupies start..tip; the free cable starts at its outlet.
    samples = [tip]
    minimum_radius = float('inf')
    for control in curves:
        poles = Array1_gp_Pnt(1,4)
        for i, point in enumerate(control,1):
            poles.SetValue(i,gp_Pnt(*point))
        curve = Geom_BezierCurve(poles)
        spine.Add(BRepBuilderAPI_MakeEdge(curve).Edge())
        for t in np.linspace(0,1,81):
            point, first, second = gp_Pnt(), gp_Vec(), gp_Vec()
            curve.D2(float(t),point,first,second)
            samples.append(np.array([point.X(),point.Y(),point.Z()]))
            cross = first.Crossed(second).Magnitude()
            if cross > 1e-10:
                minimum_radius = min(minimum_radius, first.Magnitude()**3/cross)
    spine.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*near_board),gp_Pnt(*port)).Edge())
    samples.append(port)
    # Keep the exact Bezier centreline for distance checks; radius is reserved
    # by requiring every solid to stay more than 3 mm from this wire.
    cable = spine.Wire()
    assert BRepCheck_Analyzer(cable).IsValid()
    return {'top_access':top_access,'top_plug':top_plug,'board_access':board_access,'radar_plug':radar_plug,
            'cable':cable,'path':np.array(samples),'minimum_curve_radius_mm':minimum_radius,
            'board_endpoint_xyz_mm':port.tolist()}


def cable_mesh(path):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, vtk_to_numpy
    points=vtk.vtkPoints();points.SetData(numpy_to_vtk(path.astype(np.float64),deep=True))
    line=vtk.vtkPolyLine();line.GetPointIds().SetNumberOfIds(len(path))
    for i in range(len(path)):
        line.GetPointIds().SetId(i,i)
    cells=vtk.vtkCellArray();cells.InsertNextCell(line)
    poly=vtk.vtkPolyData();poly.SetPoints(points);poly.SetLines(cells)
    tube=vtk.vtkTubeFilter();tube.SetInputData(poly);tube.SetRadius(3);tube.SetNumberOfSides(16);tube.CappingOn()
    triangles=vtk.vtkTriangleFilter();triangles.SetInputConnection(tube.GetOutputPort());triangles.Update()
    result=triangles.GetOutput()
    return vtk_to_numpy(result.GetPoints().GetData()).copy(),vtk_to_numpy(result.GetPolys().GetData()).reshape(-1,4)[:,1:].copy()


def raster_scene(mesh_list, colors, alphas, azim, elev=22, size=(1200,1400)):
    """Use a depth buffer so the screen correctly hides its rear support."""
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
    from matplotlib.colors import to_rgb
    renderer = vtk.vtkRenderer()
    renderer.SetBackground(*to_rgb('#f5f7f9'))
    renderer.SetUseDepthPeeling(True)
    renderer.SetMaximumNumberOfPeels(80)
    for (vertices, triangles), color, alpha in zip(mesh_list,colors,alphas):
        points=vtk.vtkPoints();points.SetData(numpy_to_vtk(vertices.astype(np.float64),deep=True))
        cells=vtk.vtkCellArray()
        cells.SetCells(len(triangles),numpy_to_vtkIdTypeArray(np.column_stack([np.full(len(triangles),3),triangles]).astype(np.int64).ravel(),deep=True))
        poly=vtk.vtkPolyData();poly.SetPoints(points);poly.SetPolys(cells)
        normals=vtk.vtkPolyDataNormals();normals.SetInputData(poly);normals.SetFeatureAngle(45)
        mapper=vtk.vtkPolyDataMapper();mapper.SetInputConnection(normals.GetOutputPort())
        actor=vtk.vtkActor();actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*to_rgb(color));actor.GetProperty().SetOpacity(alpha)
        actor.GetProperty().SetAmbient(.3);actor.GetProperty().SetDiffuse(.7)
        renderer.AddActor(actor)
    window=vtk.vtkRenderWindow();window.SetOffScreenRendering(True)
    window.SetSize(*size);window.SetMultiSamples(0);window.SetAlphaBitPlanes(1);window.AddRenderer(renderer)
    camera=renderer.GetActiveCamera();camera.ParallelProjectionOn()
    theta,phi=math.radians(azim),math.radians(elev)
    camera.SetPosition(600*math.cos(phi)*math.cos(theta),600*math.cos(phi)*math.sin(theta),600*math.sin(phi))
    camera.SetFocalPoint(0,0,0);camera.SetViewUp(0,0,1)
    renderer.ResetCamera();camera.Zoom(1.1);renderer.ResetCameraClippingRange()
    window.Render()
    capture=vtk.vtkWindowToImageFilter();capture.SetInput(window);capture.SetInputBufferTypeToRGB();capture.ReadFrontBufferOff();capture.Update()
    array=vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars()).reshape(size[1],size[0],3)[::-1].copy()
    window.Finalize()
    return array


def sliding_checks(parts, accessory, screen, hand, refs):
    global CENTER_Y
    # Boxes contain both rails and their webs at every position, not just the stops.
    carrier_above_base = boolean(BRepAlgoAPI_Common, parts[1],
                                box(-100, -100, BASE_TOP+.05, 200, 200, 120))
    swept = []
    for x in [-66, 52]:
        envelope = box(x, REAR_END+SLIDE_MIN, BASE_TOP, 14,
                       FRONT_END+SLIDE_MAX-REAR_END-SLIDE_MIN, 83-BASE_TOP)
        volume = overlap(envelope, parts[1])
        gap = clearance(envelope, carrier_above_base)
        assert volume < 1e-3 and gap > 1, (x, volume, gap)
        swept.append({'side': 'left' if x < 0 else 'right',
                      'bounds_board_mm': h.bounds(envelope),
                      'carrier_overlap_mm3': volume,
                      'ear_and_reinforcement_clearance_mm': gap})
    corners = np.array([panel_point(u,v,w) for u in [-66,66] for v in [-23,23] for w in [-5,0]])
    low, high = corners.min(axis=0), corners.max(axis=0)
    low[1] += SLIDE_MIN; high[1] += SLIDE_MAX
    plate_sweep = box(*low, *(high-low))
    assert overlap(plate_sweep, parts[1]) < 1e-3
    poses = []
    for dy in [SLIDE_MIN, 0, SLIDE_MAX]:
        shifted, shifted_screen = move(accessory,dy=dy), move(screen,dy=dy)
        shank_overlap = max(overlap(shifted,cylinder(1.5,8,x,y,BASE_TOP-1)) for x,y in MOUNT_HOLES)
        assert shank_overlap < 1e-3, (dy, shank_overlap)
        if dy == 0:
            routed = refs
        else:
            original_y = CENTER_Y
            try:
                CENTER_Y += dy
                routed = cable_references(parts[5])
            finally:
                CENTER_Y = original_y
        added = [shifted, shifted_screen, routed['top_plug']]
        fixed = [parts[i] for i in [1,2,3,4]]+[move(box(-48,29,4,96,40,36),dz=BASE_Z_BOARD)]
        fixed_overlap = max(overlap(a,b) for a in added for b in fixed)
        assert fixed_overlap < 1e-3, (dy, 'fixed parts', fixed_overlap)
        tool_overlap = max(overlap(cylinder(4,60,x,y,BASE_TOP+BASE_T+.1),a)
                           for x,y in MOUNT_HOLES for a in added)
        assert tool_overlap < 1e-3, (dy, 'M3 tool', tool_overlap)
        fixed_wire_gap = min(clearance(routed['cable'],a) for a in fixed+[shifted,shifted_screen,hand])-3
        assert fixed_wire_gap > .5, (dy, 'fixed cable gap', fixed_wire_gap)
        angles = []
        for angle in [0,20,40]:
            moving = [tilted(parts[i],angle) for i in [0,5,6,7]]+[tilted(refs['radar_plug'],angle)]
            maximum = max(overlap(a,b) for a in moving for b in added)
            wire_gap = min(clearance(routed['cable'],a) for a in moving)-3
            assert maximum < 1e-3 and wire_gap > .5, (dy,angle,maximum,wire_gap)
            angles.append({'angle_deg':angle,'maximum_overlap_mm3':maximum,
                           'cable_surface_clearance_mm':wire_gap,
                           'radar_plug_to_screen_mm':clearance(moving[-1],shifted_screen),
                           'radar_plug_to_typec_head_mm':clearance(moving[-1],routed['top_plug'])})
        poses.append({'shift_y_mm':dy,'M3_shank_overlap_mm3':shank_overlap,
                      'fixed_parts_overlap_mm3':fixed_overlap,'M3_tool_overlap_mm3':tool_overlap,
                      'fixed_cable_surface_clearance_mm':fixed_wire_gap,'radar_tilt_samples':angles})
    return {'slot_width_length_mm':[TRACK_WIDTH,TRACK_LENGTH],
            'M3_shank_diameter_mm':3,'mounting_axes_xy_mm':MOUNT_HOLES,
            'travel_y_mm':[SLIDE_MIN,SLIDE_MAX],'total_travel_mm':SLIDE_MAX-SLIDE_MIN,
            'continuous_rail_and_web_sweep':swept,'sampled_poses':poses,
            'note':'Continuous conservative envelopes verify rail/web clearance to fixed ear reinforcement. Radar tilt is sampled at 0/20/40 degrees.'}


def render(parts, accessory, screen, hand, report, refs):
    fonts = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    plt.rcParams['font.family'] = [f for f in ['Microsoft YaHei', 'SimHei', 'DejaVu Sans'] if f in fonts]
    plt.rcParams['axes.unicode_minus'] = False
    camera = move(box(-48,29,4,96,40,36), dz=BASE_Z_BOARD)
    n = len(parts)
    accessory_index = n+1
    all_parts = parts+[camera, accessory, screen, refs['top_plug'], refs['radar_plug']]
    all_meshes = meshes(all_parts)+[cable_mesh(refs['path'])]
    colors = ['#c69b6e', '#7f99aa', '#c1d1d9', '#a4bbc8', '#6b8a9e', '#aab6bd',
              '#359b96', '#d1a456', '#68aabb', '#e18b43', '#303e4c', '#60b091', '#bc779c', '#3f91c2']
    alphas = [1]*n+[.22, 1, 1, .9, .75, 1]
    fig = plt.figure(figsize=(19, 11), dpi=160, facecolor='#f5f7f9')
    fig.text(.035, .94, '便携屏独立附件 · 固定 60° 安装草案', fontsize=26, weight='bold', color='#263f50')
    fig.text(.035, .89, '164 × 101 × 8 mm / 200 g  ·  上端 Type-C 连至板卡后侧  ·  雷达外接头另留 10 mm', fontsize=15, color='#607986')
    for bounds, azim, title in [([.00, .12, .50, .72], -125, '操作者侧：屏幕朝后、向上倾斜'),
                               ([.49, .12, .50, .72], 45, '前侧：握把和相机区域')]:
        axis = fig.add_axes(bounds, facecolor='#f5f7f9')
        glass = np.array([panel_point(u, v, DEPTH+.08) for u, v in [(-77,-45),(77,-45),(77,45),(-77,45)]])
        glass_mesh=(glass,np.array([[0,1,2],[0,2,3]],dtype=np.uint32))
        axis.imshow(raster_scene(all_meshes+[glass_mesh],colors+['#1c3447'],alphas+[1],azim))
        axis.set_axis_off()
        axis.set_title(title, fontsize=16, color='#3b5b6f', pad=3)
    fig.text(.035, .075, '橙：开放式附件；蓝：示意数据线；绿：Type-C 接头包络；粉：雷达外接头包络。UWB 未纳入本版装配。', fontsize=12, color='#536f7f')
    fig.text(.035, .035, 'RTK 抱箍保持原朝向。原托板、盖板和手柄继续使用；接头、板卡口位及线材弯曲仍需按实物复核。', fontsize=12, color='#72838d')
    fig.savefig(ROOT/'renders/screen_addon_60deg_draft.png', facecolor=fig.get_facecolor())
    plt.close(fig)

    fig = plt.figure(figsize=(17, 9), dpi=170, facecolor='white')
    fig.text(.04, .94, '固定 60° · M3 滑轨调距、接口与握持避让', fontsize=22, weight='bold', color='#263f50')
    side = fig.add_axes([.06, .16, .44, .67])
    for i, (vertices, triangles) in enumerate(all_meshes):
        if i in [6, 7] or i >= accessory_index:
            continue
        from matplotlib.collections import PolyCollection
        side.add_collection(PolyCollection(vertices[:,[1,2]][triangles],facecolor=colors[i],edgecolors='none',alpha=.45))
    vertices, triangles = all_meshes[accessory_index]
    from matplotlib.collections import PolyCollection
    side.add_collection(PolyCollection(vertices[:,[1,2]][triangles],facecolor='#e6a05e',edgecolor='none',alpha=.6))
    corners = np.array([panel_point(0,v,w)[[1,2]] for v,w in [(-HEIGHT/2,0),(HEIGHT/2,0),(HEIGHT/2,DEPTH),(-HEIGHT/2,DEPTH)]])
    side.add_patch(Polygon(corners,facecolor='#334b5c',edgecolor='#1d3547'))
    for shift,color in [(SLIDE_MIN,'#3396ad'),(SLIDE_MAX,'#a977b8')]:
        side.add_patch(Polygon(corners+[shift,0],fill=False,edgecolor=color,linestyle='--',linewidth=1.1))
    side.plot(refs['path'][:,1],refs['path'][:,2],color='#3f91c2',linewidth=2.5)
    access_corners=np.array([panel_point(0,v,w)[[1,2]] for v,w in [(50.5,-3),(80.5,-3),(80.5,11),(50.5,11)]])
    side.add_patch(Polygon(access_corners,facecolor='#77bf9e',edgecolor='#338866',alpha=.2))
    low,high=np.array(h.bounds(refs['radar_plug'])['min']),np.array(h.bounds(refs['radar_plug'])['max'])
    side.add_patch(Rectangle((low[1],low[2]),high[1]-low[1],high[2]-low[2],facecolor='#bd7c9e',edgecolor='#a24e7d',alpha=.65))
    side.add_patch(Rectangle((-74,12),35,15,facecolor='#77bf9e',edgecolor='#338866',alpha=.2))
    side.annotate('雷达外接头：额外 10 mm',xy=(-51,87),xytext=(-10,105),arrowprops=dict(arrowstyle='->',color='#a24e7d'),fontsize=10,color='#a24e7d')
    side.annotate('上端 Type-C 插接区',xy=panel_point(0,61,7)[[1,2]],xytext=(-135,137),arrowprops=dict(arrowstyle='->',color='#338866'),fontsize=10,color='#338866')
    side.annotate('板卡后侧接线区',xy=(-58,21),xytext=(-125,-8),arrowprops=dict(arrowstyle='->',color='#338866'),fontsize=10,color='#338866')
    side.add_patch(Rectangle((-45,-112),90,122,facecolor='#71b392',alpha=.14,edgecolor='#2b875a',linestyle='--',linewidth=1.5))
    side.text(-42,-77,'握持预留区\nØ90 × 高122\n（规划假设）',fontsize=11,color='#2a8056')
    side.annotate('屏幕与手柄错开',xy=(-105,17),xytext=(-138,-28),arrowprops=dict(arrowstyle='->',color='#46687a'),color='#46687a',fontsize=12)
    side.annotate('现有后侧 M3 孔',xy=(-30,62.5),xytext=(6,45),arrowprops=dict(arrowstyle='->',color='#9c653c'),color='#9c653c',fontsize=11)
    center = panel_point(0,-HEIGHT/2,0)
    side.plot([center[1],center[1]+32],[center[2],center[2]],'--',color='#80949f')
    from matplotlib.patches import Arc
    side.add_patch(Arc((center[1],center[2]),44,44,theta1=0,theta2=60,color='#b8733e'))
    side.text(center[1]+20,center[2]+9,'60°',fontsize=12,color='#a96634')
    side.set(xlim=(-148,78),ylim=(-130,145),xlabel='后侧 ← Y (mm) → 前侧',ylabel='Z (mm)',title='侧视布局：托板、盖板、手柄与屏幕')
    side.set_aspect('equal');side.grid(alpha=.18)
    detail = fig.add_axes([.53,.31,.44,.50],facecolor='#f3f6f8')
    detail.imshow(raster_scene(meshes([accessory]),['#dc8c48'],[1],60,30,size=(1400,850)))
    detail.set_axis_off()
    detail.set_title('独立开放背架：两条连续长槽，每槽两颗 M3 压紧',fontsize=13,color='#36586c')
    gap=min(item['ear_and_reinforcement_clearance_mm'] for item in report['mounting_tracks']['continuous_rail_and_web_sweep'])
    fig.text(.55,.135,'M3 长槽 3.6 × 25 mm；安装脚厚 4 mm；配 Ø8 mm 垫片\n向外 10 mm / 向内 2 mm，总行程 12 mm\n全行程包络距耳板加固脚 ≥ %.2f mm\n屏幕 M4 槽适应约 71～77 mm 孔距；上端中央开放插线\n原 RTK 朝向不变；雷达额外 10 mm 接头已纳入检查'%gap,fontsize=11,color='#536f7f',linespacing=1.7)
    fig.text(.04,.055,f"新增件与屏幕均未进入绿色握持包络；模型最小间隙：附件 {report['hand_space_clearance_mm']['accessory']:.1f} mm，屏幕 {report['hand_space_clearance_mm']['screen']:.1f} mm。",fontsize=12,color='#37674f')
    fig.text(.04,.022,'蓝 / 紫虚线分别为向外 / 向内滑动极限。线束与接口为规划包络；实际接头外壳、口位和线材弯曲需实物复核。',fontsize=10,color='#7b8b94')
    fig.savefig(ROOT/'renders/screen_addon_60deg_detail.png',facecolor='white')
    plt.close(fig)

    fig,axis=plt.subplots(figsize=(11,9),dpi=170,facecolor='white')
    carrier_above_base=boolean(BRepAlgoAPI_Common,parts[1],box(-100,-100,BASE_TOP+.05,200,200,120))
    vertices,triangles=meshes([carrier_above_base])[0]
    axis.add_collection(PolyCollection(vertices[:,:2][triangles],facecolor='#b4bec6',edgecolors='none',alpha=.8))
    for x in [-66,52]:
        axis.add_patch(Rectangle((x,REAR_END+SLIDE_MIN),14,FRONT_END+SLIDE_MAX-REAR_END-SLIDE_MIN,
                                 facecolor='#75b99a',edgecolor='#33805e',alpha=.2,linestyle='--'))
        axis.add_patch(Rectangle((x,REAR_END),14,FRONT_END-REAR_END,facecolor='#e5a061',edgecolor='#b56d32',alpha=.8))
        axis.add_patch(Rectangle((x+(11.5 if x<0 else 0),REAR_END),2.5,-20-REAR_END,
                                 facecolor='#b97034',edgecolor='none',alpha=.8))
        from matplotlib.patches import FancyBboxPatch, Circle
        axis.add_patch(FancyBboxPatch((x+7-TRACK_WIDTH/2,TRACK_CENTER_Y-TRACK_LENGTH/2),TRACK_WIDTH,TRACK_LENGTH,
                                      boxstyle=f'round,pad=0,rounding_size={TRACK_WIDTH/2}',facecolor='white',edgecolor='#7d4e28'))
        for y in [-35,-25]:
            axis.add_patch(Circle((x+7,y),4,facecolor='#466b84',edgecolor='#23465f',alpha=.55))
            axis.add_patch(Circle((x+7,y),1.5,facecolor='white',edgecolor='#23465f'))
    axis.annotate('向内 2 mm',xy=(40,FRONT_END+2),xytext=(40,FRONT_END-11),
                  arrowprops=dict(arrowstyle='->',color='#6b5587'),ha='center',fontsize=11,color='#6b5587')
    axis.annotate('向外 10 mm',xy=(40,REAR_END-10),xytext=(40,REAR_END+5),
                  arrowprops=dict(arrowstyle='->',color='#338aa1'),ha='center',fontsize=11,color='#338aa1')
    axis.text(0,-48,'绿色虚线：滑轨与加强筋\n全行程的保守包络\n\n左右两侧距固定耳板加固脚\n均 ≥ %.2f mm'%gap,
              ha='center',va='center',fontsize=13,color='#357759')
    axis.text(0,-75,'安装脚厚 4 mm\n每槽两颗 M3 + Ø8 垫片\n原底座无需重印',ha='center',fontsize=12,color='#8d592c')
    axis.set(xlim=(-73,73),ylim=(-91,10),xlabel='X (mm)',ylabel='后侧 ← Y (mm) → 前侧',
             title='滑轨全行程避让 · 俯视投影')
    axis.set_aspect('equal');axis.grid(alpha=.15)
    fig.text(.08,.065,'灰：原耳板与加固脚（底座顶面以上）；橙：滑轨；蓝：固定 M3 螺丝与垫片。',fontsize=11,color='#657d8c')
    fig.text(.08,.032,'Y = −35 / −25 mm 四点固定；滑轨经过的其余孔位不要留凸起螺丝头。间隙为 CAD 核验值，需试装。',fontsize=10,color='#7b8b94')
    fig.savefig(ROOT/'renders/screen_addon_slide_clearance.png',facecolor='white')
    plt.close(fig)


def main():
    source = ROOT/'step/standing_device_with_rtk_v6_metal.step'
    protected = [p for p in (ROOT/'step').glob('*.step') if p.name != 'standing_device_with_screen_DRAFT.step']
    before = {p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    parts = children(h.read_step(source))
    assert len(parts) == 8
    accessory = make_accessory()
    screen = panel_placed(box(-WIDTH/2,-HEIGHT/2,0,WIDTH,HEIGHT,DEPTH))
    hand = cylinder(45,122,0,0,-112)
    refs = cable_references(parts[5])
    names = ['radar_plate','B_carrier','upper_cover','lower_cover','handle','MID360','RTK','GNSS']
    additions = [('accessory',accessory),('screen',screen),('typec_plug_reference',refs['top_plug'])]
    collision = []
    for label, added in additions:
        for name, part in zip(names,parts):
            value=overlap(added,part)
            assert value < 1e-3,(label,name,value)
            collision.append({'new_part':label,'existing':name,'overlap_mm3':value})
    assert overlap(accessory,screen) < 1e-3
    camera=move(box(-48,29,4,96,40,36),dz=BASE_Z_BOARD)
    for label,item in additions:
        assert overlap(item,camera) < 1e-3,(label,'camera')
    hand_clearance={name:clearance(item,hand) for name,item in [('accessory',accessory),('screen',screen)]}
    assert min(hand_clearance.values()) > 5
    cable_checks=[]
    for name,item in list(zip(names,parts))+[('accessory',accessory),('screen',screen),('radar_external_plug',refs['radar_plug']),('hand_space',hand)]:
        distance=clearance(refs['cable'],item)
        assert distance > 3.5,('cable radius 3 mm',name,distance)
        cable_checks.append({'object':name,'centreline_clearance_mm':distance,'clearance_after_radius_mm':distance-3})
    connector_checks=[]
    for name in ['top_access','board_access']:
        region=refs[name]
        values=[overlap(region,item) for item in parts+[accessory,screen,refs['radar_plug']]]
        assert max(values)<1e-3,(name,values)
        connector_checks.append({'name':name,'bounds_board_mm':h.bounds(region),'maximum_overlap_mm3':max(values)})
    radar_clearance={name:clearance(refs['radar_plug'],item) for name,item in [('screen',screen),('accessory',accessory),('typec_plug',refs['top_plug'])]}
    assert min(radar_clearance.values()) > 3
    access=[]
    for x,y in MOUNT_HOLES:
        assert overlap(parts[1],cylinder(1.65,4.4,x,y,BASE_Z_BOARD-.2))<1e-3
        tool=cylinder(4,60,x,y,BASE_TOP+BASE_T+.1)
        assert max(overlap(tool,item) for item in parts+[accessory,screen])<1e-3
        access.append({'xy_mm':[x,y],'tool_diameter_mm':8,'vertical_tool_height_mm':60})
    tilt=[]
    for angle in [0,20,40]:
        moving=[tilted(parts[i],angle) for i in [0,5,6,7]]+[tilted(refs['radar_plug'],angle)]
        maximum=max(overlap(item,added) for item in moving for _,added in additions)
        assert maximum<1e-3,(angle,maximum)
        wire_distance=min(clearance(refs['cable'],item) for item in moving)
        assert wire_distance>3.5,('tilt cable clearance',angle,wire_distance)
        tilt.append({'angle_deg':angle,'maximum_overlap_mm3':maximum,'cable_surface_clearance_mm':wire_distance-3,
                     'radar_plug_to_typec_plug_clearance_mm':clearance(moving[-1],refs['top_plug'])})
    tracks=sliding_checks(parts,accessory,screen,hand,refs)
    print_shape=move(accessory,dz=-h.bounds(accessory)['min'][2])
    target=ROOT/'exports/screen_addon_60deg_DRAFT.step'
    h.export_compound([print_shape],target)
    assert h.count(h.read_step(target),TopAbs_SOLID)==1
    assert math.isclose(solid_volume(h.read_step(target)),solid_volume(accessory),abs_tol=1e-3,rel_tol=1e-6)
    assembly=ROOT/'step/standing_device_with_screen_DRAFT.step'
    h.export_compound(parts+[accessory,screen,refs['top_plug'],refs['radar_plug'],refs['cable']],assembly)
    reread=children(h.read_step(assembly))
    assert len(reread)==13
    for index in range(8):
        assert h.bounds(reread[index])==h.bounds(parts[index]),index
    report={'status':'COMPACT CABLE-ACCESS DRAFT - PHYSICAL TRIAL FIT PENDING','date':'2026-11-23',
        'screen_reference':{'width_mm':WIDTH,'height_mm':HEIGHT,'thickness_upper_envelope_mm':DEPTH,'mass_g':MASS,'angle_above_board_deg':ANGLE,
            'rear_plane_center_board_xyz_mm':[0,CENTER_Y,CENTER_Z],'M4_hole_pitch_mm':SCREEN_PITCH,'slot_width_length_mm':[SLOT_WIDTH,SLOT_LENGTH],'possible_horizontal_pitch_range_mm':[71,77]},
        'rtk_orientation':'Unchanged; original assembly instances and source files preserved. No RTK reclocking required.',
        'uwb':'Excluded from this layout as requested.',
        'mounting_foot_thickness_mm':BASE_T,
        'side_reinforcement':{'count':2,'thickness_mm':2.5,
            'upper_edge_YZ_mm':[[float(value) for value in panel_point(0,23,-3)[1:]],[-20,BASE_TOP+BASE_T]],
            'profile':'Upper wedge removed along the user-marked diagonal; lower triangular support retained.'},
        'mounting_tracks':tracks,
        'fixing':f'Two 3.6 x 25 mm continuous slots; four existing M3 axes X=+/-59,Y=-35/-25 on B top, two screws per slot with OD 8 mm washers. Feet {BASE_T:g} mm thick. Travel outward 10 / inward 2 mm. Select screw length for actual engagement; keep other holes under rails free of raised screw heads.',
        'installation_order':['Attach the original radar mating connector first.','Attach screen to the independent accessory using correctly sized M4 screws.','Use four M3 screws and OD 8 mm washers through both slots; keep unused holes under sliding rails free of raised screw heads.','Slide both sides together within the slot stops, then tighten all four M3 screws.','Insert top-centre Type-C cable and connect the board rear port through the open frame.'],
        'accessory_bounds_board_mm':h.bounds(accessory),'screen_bounds_board_mm':h.bounds(screen),
        'hand_planning_envelope':{'radius_mm':45,'z_mm':[-112,10],'meaning':'Layout allowance, not validated anthropometry'},
        'hand_space_clearance_mm':hand_clearance,'existing_parts_overlap':collision,'M3_tool_access':access,'radar_tilt_checks':tilt,
        'cable_planning':{'diameter_envelope_mm':6,'minimum_curve_radius_in_example_mm':refs['minimum_curve_radius_mm'],
            'board_endpoint_xyz_assumed_mm':refs['board_endpoint_xyz_mm'],'top_access_local_uv_w_mm':{'u':[-20,20],'v':[50.5,80.5],'w':[-3,11]},
            'board_rear_access_mm':{'x':[19,49],'y':[-74,-39],'z':[12,27]},'wire_clearance_checks':cable_checks,'connector_access_checks':connector_checks},
        'radar_external_connector':{'added_rear_projection_mm':10,'bounds_board_mm':h.bounds(refs['radar_plug']),
            'note':'Existing rear connector outline expanded by 2 mm in X and Z, plus 10 mm outward along rear -Y. Confirm actual mating plug.'},
        'radar_connector_clearance_mm':radar_clearance,'source_sha256':before,
        'draft_part':target.relative_to(ROOT).as_posix(),'draft_assembly':assembly.relative_to(ROOT).as_posix(),
        'limitations':['Screen and mating connectors are planning envelopes, not detailed manufacturer CAD.',
            'The board rear Type-C endpoint is assumed within the known connector region; exact PCB port positions need physical confirmation.',
            'Cable is an example route: centreline distances reserve a 3 mm radius; actual cable bend requirements and connector overmoulds may differ.',
            'No print strength, strain-relief, ergonomics, optical point-loss or physical assembly testing. Original parts do not require reprinting.']}
    render(parts,accessory,screen,hand,report,refs)
    for p in protected:
        assert sha(p)==before[p.relative_to(ROOT).as_posix()],p
    for p in [target,assembly,ROOT/'renders/screen_addon_60deg_draft.png',ROOT/'renders/screen_addon_60deg_detail.png',ROOT/'renders/screen_addon_slide_clearance.png']:
        report.setdefault('outputs_sha256',{})[p.relative_to(ROOT).as_posix()]=sha(p)
    (ROOT/'reports/screen_addon_20261123_draft.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'part':str(target),'hand_clearance_mm':hand_clearance,'radar_external_plug_clearance_mm':radar_clearance,
        'RTK_orientation_unchanged':True,'source_files_preserved':len(protected),'tilt_checks':tilt,
        'mounting_tracks':tracks},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
