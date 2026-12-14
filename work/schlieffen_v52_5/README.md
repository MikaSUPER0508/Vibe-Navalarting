# 施里芬 V52.5 物理水线 2026-12-13

当前游戏库成品 Schlieffen_V52.5.na，原版 V52.4 快照为 input.na。用户要求物理水线通过 0000FF 标记并保留排水、HP 和双中心。哈希与改件见 check.json。

本机 Assembly-CSharp.dll SHA256 7040330EFDB5E70E3220280360EFACABF7613308FDCD1159C605A3B1BD7C9448 使用 Data_Manager.CalculateShipData 调用 ShipDisplacement.BuildFromParts。普通件按局部碰撞盒中心与半尺寸变换得上下界，区间内按浸水比例计入。旧轴心算法对该版无效。主船型不变，原有三层内部板各由六个横向分段改成三列两段，保持轴心质量矩和体积矩。运行 boxes.py、modboxes.py、build.py、verify.ps1，依赖 V52.3 校准资料和本地 inspect 源码。验证使用原排水算法及简化 Unity 数值类型，结果见 verify.txt，质量按历史船坞值加配置差量估计。未实机加载，下一步核对船坞和静止海试。
