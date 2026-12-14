# V2 3000 件完成
输出：C:\Users\11596\Documents\ChatGPT\Navalart船体制作\outputs\Petropavlovsk_V2_3000\Petropavlovsk_V2_3000.na
游戏存档：C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V2_3000.na
SHA256：365d82e880f6f0867c412b0b12fb101f416670b5e078ff4d7373a936f1883bbe
预算正好3000，船壳1520，木面205，勾边405，推进轴/轴壳/支架384。
用户已明确解除旧40件推进结构上限。仍用单层主甲板，金属边内缩.4m、下埋.3m。用户最新红框水上艏部大三角平面已重做为弧形过渡；艏尖、甲板边缘连续。
本轮从游戏真实input.na（1893件）开始。保护498个未涉及原件，保留上层X+47.02644侧移和3个35616模组炮塔；用户输入已删除的舵件不恢复。V1和Save1不覆盖。
几何基准仍是原始OBJ，比例1，不套旧项目15倍。
入口build.py（加载V1只读几何定义，执行最终 source_surface_rebuild）。前面的包络研究未作为交付推进几何使用；最终按原表面拼成闭合701、向内封15mm，外形核对通过。
nativefloat使用9有效数字往返表示，二进制共享坐标解，无需强行五位小数。
验证validation.json，推进结构源对照propulsion_audit.json，预览由实际最终XML生成并绑定SHA。
尚未游戏内加载验证。渲染前移除PYTHONPATH，建模Python3.12使用旧项目pylibs。
