"""Orthographic side views of the currently exported screen-addon draft."""
import json

import matplotlib.pyplot as plt
from matplotlib.patches import Arc
import numpy as np

import preview_screen_addon as p


def side_image(mesh_list, colors, alphas, limits, width=1200):
    import vtk
    from matplotlib.colors import to_rgb
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
    y0,y1,z0,z1=limits
    height=round(width*(z1-z0)/(y1-y0))
    renderer=vtk.vtkRenderer();renderer.SetBackground(1,1,1)
    renderer.SetUseDepthPeeling(True);renderer.SetMaximumNumberOfPeels(80)
    for (vertices,triangles),color,alpha in zip(mesh_list,colors,alphas):
        points=vtk.vtkPoints();points.SetData(numpy_to_vtk(vertices.astype(np.float64),deep=True))
        cells=vtk.vtkCellArray()
        cells.SetCells(len(triangles),numpy_to_vtkIdTypeArray(np.column_stack([np.full(len(triangles),3),triangles]).astype(np.int64).ravel(),deep=True))
        poly=vtk.vtkPolyData();poly.SetPoints(points);poly.SetPolys(cells)
        normals=vtk.vtkPolyDataNormals();normals.SetInputData(poly);normals.SetFeatureAngle(45)
        mapper=vtk.vtkPolyDataMapper();mapper.SetInputConnection(normals.GetOutputPort())
        actor=vtk.vtkActor();actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*to_rgb(color));actor.GetProperty().SetOpacity(alpha)
        actor.GetProperty().SetAmbient(.4);actor.GetProperty().SetDiffuse(.6)
        renderer.AddActor(actor)
    window=vtk.vtkRenderWindow();window.SetOffScreenRendering(True)
    window.SetSize(width,height);window.SetMultiSamples(0);window.SetAlphaBitPlanes(1);window.AddRenderer(renderer)
    camera=renderer.GetActiveCamera();camera.ParallelProjectionOn()
    camera.SetPosition(700,(y0+y1)/2,(z0+z1)/2)
    camera.SetFocalPoint(0,(y0+y1)/2,(z0+z1)/2);camera.SetViewUp(0,0,1)
    camera.SetParallelScale((z1-z0)/2);renderer.ResetCameraClippingRange()
    window.Render()
    capture=vtk.vtkWindowToImageFilter();capture.SetInput(window);capture.SetInputBufferTypeToRGB();capture.ReadFrontBufferOff();capture.Update()
    result=vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars()).reshape(height,width,3)[::-1].copy()
    window.Finalize()
    return result


def main():
    report=json.loads((p.ROOT/'reports/screen_addon_20261123_draft.json').read_text(encoding='utf-8'))
    assembly=p.ROOT/'step/standing_device_with_screen_DRAFT.step'
    before=p.sha(assembly)
    assert before==report['outputs_sha256'][assembly.relative_to(p.ROOT).as_posix()]
    parts=p.children(p.h.read_step(assembly));assert len(parts)==13
    refs=p.cable_references(parts[5])
    meshes=p.meshes(parts[:12])+[p.cable_mesh(refs['path'])]
    colors=['#bac6cc']*6+['#70a7a2','#c6b18c','#e28d43','#304b60','#6abf9c','#bc769b','#3e90be']
    alphas=[1]*10+[.9,.8,1]
    fonts={f.name for f in p.matplotlib.font_manager.fontManager.ttflist}
    plt.rcParams['font.family']=[f for f in ['Microsoft YaHei','SimHei','DejaVu Sans'] if f in fonts]
    plt.rcParams['axes.unicode_minus']=False
    fig=plt.figure(figsize=(16,10),dpi=170,facecolor='white')
    fig.text(.04,.94,'当前屏幕附件 · 正交侧视图',fontsize=25,weight='bold',color='#263f50')
    fig.text(.04,.89,'沿 X 方向观察；左为设备后侧，右为前侧。屏幕与滑轨均处于当前默认安装位置。',fontsize=13,color='#617c8c')
    view=fig.add_axes([.04,.13,.48,.7])
    limits=(-145,90,-138,210)
    view.imshow(side_image(meshes,colors,alphas,limits),extent=limits,origin='upper')
    view.set(xlim=limits[:2],ylim=limits[2:],xlabel='后侧 ← Y (mm) → 前侧',ylabel='Z (mm)',title='整机侧视')
    view.grid(alpha=.12)
    def label(axis,text,xy,at,color='#526f81'):
        axis.annotate(text,xy=xy,xytext=at,color=color,fontsize=11,
                      arrowprops=dict(arrowstyle='->',color=color))
    label(view,'屏幕：厚度按 8 mm 包络',(-86,72),(-141,94),'#304b60')
    label(view,'新增独立附件',(-55,76),(-138,46),'#b96f31')
    label(view,'上端中央 Type-C',(-57,112),(-140,157),'#378668')
    label(view,'雷达额外 10 mm 接头',(-51,87),(-36,140),'#a65c86')
    label(view,'手柄',(0,-60),(34,-78))
    center=p.panel_point(0,-p.HEIGHT/2,0)
    view.plot([center[1],center[1]+31],[center[2],center[2]],'--',color='#899ca7',linewidth=1)
    view.add_patch(Arc((center[1],center[2]),42,42,theta1=0,theta2=60,color='#b7743f'))
    view.text(center[1]+19,center[2]+8,'60°',fontsize=12,color='#b7743f')

    detail=fig.add_axes([.57,.4,.4,.38])
    limits=(-122,8,30,91)
    detail.imshow(side_image([meshes[8]],[colors[8]],[1],limits),extent=limits,origin='upper')
    detail.set(xlim=limits[:2],ylim=limits[2:],xlabel='后侧 ← Y (mm) → 前侧',ylabel='Z (mm)',title='附件侧面放大（隐藏原主体）')
    detail.grid(alpha=.15)
    label(detail,'保留下部加强筋',(-46,68.5),(-46,86),'#b96f31')
    detail.annotate('',xy=(-6,p.BASE_TOP),xytext=(-6,p.BASE_TOP+4),arrowprops=dict(arrowstyle='<->',color='#7a512d'))
    for z in [p.BASE_TOP,p.BASE_TOP+4]:
        detail.plot([-10.5,-4],[z,z],color='#7a512d',linewidth=.8)
    detail.text(-3,63,'4 mm',fontsize=10,color='#7a512d')
    detail.annotate('',xy=(-50,51),xytext=(-24,51),arrowprops=dict(arrowstyle='<->',color='#3d8da2'))
    detail.text(-54,45,'前后滑动方向',fontsize=11,color='#3d8da2')
    fig.text(.58,.29,'安装脚内设两条 M3 长槽（3.6 × 25 mm）\n相对默认位置：向外 10 mm、向内 2 mm\n固定 60° 倾角；原主体与 RTK 朝向保持不变',fontsize=13,color='#536f7f',linespacing=1.8)
    fig.text(.04,.055,'橙：附件；深蓝：屏幕；蓝线 / 绿 / 粉：线缆、Type-C 与雷达接头规划包络。接口与线缆仍需实物试装。',fontsize=11,color='#738795')
    output=p.ROOT/'renders/screen_addon_side_view.png'
    fig.savefig(output,facecolor='white');plt.close(fig)
    assert p.sha(assembly)==before
    print(json.dumps({'image':str(output),'source_assembly_sha256':before,'source_unchanged':True,'view':'orthographic +X; horizontal +Y; vertical +Z'},ensure_ascii=False))


if __name__=='__main__':
    main()
