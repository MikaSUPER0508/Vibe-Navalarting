# 船体精简阶段

按2026-11-12实际ShipSaves V13快照工作，原4804件，输入SHA256 fc0c9d7c63b3ba4783ab72bcf0837775bc5d425e7d66d1bb9464f999fa60c29f。

首轮314次相邻凸体并集合并，303个重写组件，4490件。独立1120600表面样点检查最大距离0.0000168753米，通过；并非简单对非凸外壳取凸包。之后删除3个完全被同类实体包含的冗余件，另将3组同脚印、Y方向重叠的直棱柱合并。最终4484件，比当前输入减少320件（6.66%）。

最终candidate.na SHA256 d026033fbc6ae140f5c38f4d1175bb4376aa1c2895e40cc1791a84dfbe457eba。4181个原件XML精确保留；材质/物理/装甲/全部编组关系按映射保留，水线1组，原生75及旋转零件保护。当前用户编辑位置、配色不套用旧版本覆盖。独立最终证明audit/final_validation.json；主验证validation.json；渲染比较visual_review.json。代码从input.na可恢复，first_candidate.na为首轮冻结阶段。

打包安装使用deliver.py，生成delivery.json；--install先检查当前ShipSaves输入哈希仍一致，再写入已验证候选。installation.json存在时先核对实际文件与最终hash，不重复安装。before目录有精确源文件备份。游戏内加载未验证。当前是船体精简任务，不修改单独舰桥V16，不改编组8工程的全局继续工作记录。
