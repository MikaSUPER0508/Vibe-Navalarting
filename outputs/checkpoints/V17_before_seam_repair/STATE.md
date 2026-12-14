# V17 接缝/错位修复恢复点

用户图a6330f1f...和cf8267b4...要求按OBJ坐标/斜率修复侧窗台、下平台接塔身以及塔侧墙的点线/大缝；新图5cdcdb40...明确清除短小补丁/窄条及不必要穿模，不再以补片盖缝。

输入work/seams_v17/input.na，当前ShipSaves V16，1113件，SHA256 bf3450b29a978dd4522711b4da8da5d0deb443d4b47fe785801d6824dffa3c92。input_parts.json对应实际XML世界坐标。OBJ work/group8_v15/reference.obj已15x米制，offset[0,-5.808002,.7892512]。

upper代理v17_upper_sills负责Y>=15的三层侧窗台/曲台基座/外缘/铺层，新增ID2000–2499；lower代理v17_lower_facades负责Y<15的低塔壁及下平台、特别521–549的独立+25X下塔基，新增ID2500–2999。当前将塔基移开25米是用户编辑摆放，修其形状但不移回；其他移位结构同理不擅自复位。

两代理各写子目录build.py/candidate.na/patch.json，schema为remove_ids、replacements{oldid:partXML}、additions[{id,xml,source_ids,category,label}]。根代理负责合并、保留重叠编组、核验新拓扑与共用边界、同角度实际XML渲染、版本化安装和打包。V16正确主墙1413及源肩1415–1426不得回退。

基线before与before_detached已渲，views.json含upper_side/lower_join/overall/opposite与detached_base/detached_side。lower_side旧相机太靠近+25X分离件，before_detached才可作下塔基可靠参考。diagnose.py产物native_face_risks.json/coplanar_overlaps.json为数值定位工具；大量内部共面接触也被计入，不能把其总数当可见问题数。部分旧701扭折则需按实际F修正。

最终要求原生.na、总数<=1500、小数5位、外轮廓及窗台曲线保留、整平墙面尽量1–2件、无外露短碎补丁；游戏内加载未测试时必须明确。用户已授权直接输出ShipSaves、保留旧档；写外部目录通过escalated命令申请工具权限即可，不重复问用户。
