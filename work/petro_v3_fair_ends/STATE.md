# V3 完成
交付：C:\Users\11596\Documents\ChatGPT\Navalart船体制作\outputs\Petropavlovsk_V3_OBJ_Hull\Petropavlovsk_V3_OBJ_Hull.na
安装：C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V3_OBJ_Hull.na
SHA256：e91ac760c7ca44dbb4e5ab24c26e3881a66a3f739cdc16631b0b028d0167e6c3
输入：原 V2，未检测到后续手工修改；870 件原字段保护。
3000 总件数，船壳 1379，木甲板 335，金属边 416。
推进结构384原样保留，侧移上层和3座模组炮塔保留。
正X源侧面求可见包络，按原OBJ面及对角线制作。斜向原边缘保留；不再用恒Z零宽裁切。
所有新件以闭合701实体完成，原三角面第四角沿旧边增加中点，避免原先每三角面分3小块。浮点误差下易折叠的极窄源碎面不保留。
顶端.3m源皮肤直接划分木芯及金属边，平面内缩.4m且艏艉包覆，无外贴穿模。
源三维有界三角面距离作为权威检查；X射线包络在锚坑悬边和水平面不唯一，因此仅留作诊断，不作为表面距离通过条件。
真实XML重新读回浮点，无新件折叠；几何/外表面采样离线通过。游戏内未验证。
render.py 生成 hull 与 layout，均匹配最终SHA。
