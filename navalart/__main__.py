"""支持 ``python -m navalart``，与 ``navalart`` 控制台脚本等价。"""
from .cli import main

raise SystemExit(main())
