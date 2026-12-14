from render import HERE,PANELS,panel,source_scene,ship_scene
scenes = [('原始 OBJ ×15',*source_scene()),('实档 V27', *ship_scene(HERE/'input.na')),('围板甲板候选', *ship_scene(HERE/'bridge_trial.na'))]
panels = [PANELS[i] for i in (3,4,5)]
panels += [
    ('新围板与抬高分段翼台',(0,20.6,22.9),(1,.65,-.37),33,(18.55,26.2,19.75,21.2)),
    ('桥台木铺面接缝',(2.8,22.42,25.0),(1,1.37,-.16),44,(20.6,32.2,22.16,22.42)),
    ('主舰桥后缘围板 · 左舷',(-1.4,28.76,20.21),(-1,.26,-.63),65,(19.1,24.6,26.9,30.0))]
panel(HERE/'bridge_comparison.png',scenes,panels,'施里芬 · 舰桥围板和甲板')
