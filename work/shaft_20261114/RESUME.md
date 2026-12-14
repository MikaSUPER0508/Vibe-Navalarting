# 四轴、支架与舵重建

当前用户源：ShipSaves/HMS St Vincent V13 - Completed Hull.na，input.na SHA256 018786c67de82a8c43cf7a9e053075c3b8760bf814a8fb9efef8e87650d0eb2b，4584件。不要误写同文件夹旧名Completed Hull and Save1 Bow.na。

原OBJ固定15倍：D盘旧workspace/work/source/圣文森特.obj，SHA a121daeeae604aff1d8fd8404c991bd5274044a2ad1c1ef7cab985afddf02129。ref/shaft_profiles.json为四轴端点和轴套四环拟合，引用source groups455与63，propellers120121123124仅作定位。不装桨叶。

用户已明确删除原示例螺旋桨49实例4581和支架87实例4583。初期只做轴，随后用户新要求：推进轴也做支架（轴+支架仍40件内）；原舵机/水下舵叶和舵轴也顺便重做，舵本身10件以内。因此早期“不做独立支架”的限制已被覆盖。

20件全0号轴已建好并双重核验，candidate SHA 55a9ccfed62c06e0d77d97029a95c4b631ec163abdb04842bee7b859d58bd865，总4602件；原4582件精确保留。冻结备份checkpoints/shafts20。端点8.48e-6m、半径3.39e-6m、左右镜像1.43e-14m，轴接壳轴线交叠至少1.459m。实际Blender0号坐标交叉核验最大7.65e-6m。颜色按source UV暗铜褐。

仍在推进：obj_shaft_reference代理提取支架；rudder_rebuild_10代理独占rudder目录，构造<=10件及旧舵删除清单。主代理仅在本目录整合新增/删件，检查所有支架轴套与船壳接触、舵叶轮廓与船体边界、保留其余原XML，更新候选验证和离线图，最后打包并直接写入用户当前指定存档（需源hash未变，备份先行）。尚未安装20轴阶段，勿误当任务已结束。不得修改独立舰桥V16或全局继续工作.md。

最终冻结阶段：final_candidate.na共4623件，SHA256 60c06842fe6be0c48122aed0873f0c1353cc6ca53fe5fe8891fe546f9dafbd9b。20轴+16支架=36件；9舵叶段+1圆舵轴=10件；46新增全部原生0号。只删除原示例4581/4583及原舵叶170–174，其余4577原件XML精确保持。推进热键8，舵热键9，原8组保留（仅去掉对应删件）。支架8腿两端接触核验，根部至少8cm入壳；舵轴原源末端悬空，现延至Y−8.12进入叶片0.179m。舵保留缺口和渐薄，后下圆角按低件数折线化，最大外轮廓近似差0.303m、侧面面积对称差1.914%，不是44mm；旧1.466m Hausdorff为微米断缝内边界度量污染，已由独立审计说明。

final_validation.json、visual_review.json、reference/support_validation.json、rudder/validation.json与reference/rudder_profile_audit.json通过并绑定对应最终几何。actual XML 6视图在final_after，主代理已查看底视、舵侧视及先前斜下视。下一步deliver.py打包，再deliver.py --install；installation.json存在时先核对当前ShipSaves的最终SHA，不重复覆盖。用户若改源hash必须三向合并，不能用旧阶段覆盖。阶段归档、游戏内验证状态以delivery/installation凭据为准，游戏未加载。
