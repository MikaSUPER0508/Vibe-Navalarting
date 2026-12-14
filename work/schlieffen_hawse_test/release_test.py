import json
from pathlib import Path

from build_test import BASELINE, FINAL, OUT
from survey_test import BASE, sha


def main():
    report=json.loads((OUT/'Verification.json').read_bytes())
    assert sha(BASE)==sha(BASELINE)==report['baseline_sha256']
    assert sha(FINAL)==report['sha256']
    assert report['structure'] and report['diff'] and not report['forward_701_failures']
    assert report['mirror_701_m']<.00001
    for checked in report['channels'].values():
        assert all(not p['blocked_rays'] for p in checked['probes'])
        assert all(not p['blocked'] for p in checked['visible_circular_aperture'])
    viewer=OUT/'Hawse_Test_3D.html'
    assert sha(FINAL) in viewer.read_text(encoding='utf-8')
    assert (OUT/'Hawse_Orbit_Review.png').is_file() and (OUT/'Hawse_Orbit.gif').is_file()
    summary={zone:{k:x for k,x in detail['new_panels'].items()} for zone,detail in report['channels'].items()}
    high=max(c['junctions']['outside']['host_match_m']['max_m'] for c in report['channels'].values())
    fit=max(j['pipe_endpoint_vertex_match_m']['max_m'] for c in report['channels'].values() for j in c['junctions'].values())
    note=f'''# 施里芬 V7 雷暴式锚洞试验

以原 V7 为底稿，仅替换三处锚洞的管件和衬板。原档完整保留。全船 {report['parts']} 件，锚窝与锚筒组 {report['anchor_group_before']} → {report['anchor_group']} 件。移除 {report['removed']} 件，新增 {report['added']} 件，逐件比对的 {report['retained_parts_exact']} 件完全一致。

真实样本是雷暴 V52 的 `11897`、`11970` 和 `12043`。本次沿用 1148 直通管、深蓝孔内与同层大块衬板。三处各保留一个短原版圆口作为入口，圆口到长管之间用同一圈 8 块衬板相接。甲板口去掉原来的上凸短环，左右艏各用 {summary['BowR']['deck']} 块，艉用 {summary['Stern']['deck']} 块。左右艏成对镜像。

用实际存档网格生成 36 帧透视环绕，并检查了外观和剖切。离线沿三根长管轴线以及三处外圆口法线抽样，均未发现网格挡住开口。管端和新衬板连接点的最大测量误差约 {fit*1000:.3f} 毫米。新衬板隐藏外边到旧船壳的最大测点距离约 {high*1000:.1f} 毫米，试验范围内未全周重切船壳。游戏内碰撞尚未实测。

`Hawse_Test_3D.html` 可拖动环绕并切换剖切，`Hawse_Orbit.gif` 显示同一视角下的 V7 和试验档。逐件差异及通径采样见 `Verification.json`。
'''
    (OUT/'试验说明.md').write_text(note,encoding='utf-8')
    # The trial stays as an independent save file in the project outputs.
    print(FINAL,sha(FINAL),report['parts'],report['anchor_group'])


if __name__=='__main__':
    main()
