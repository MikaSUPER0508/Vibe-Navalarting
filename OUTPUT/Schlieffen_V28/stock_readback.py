"""Read the four remaining installed stock meshes used by the V27 snapshot."""
import sys

import numpy as np

from geometry import HERE, PROJECT

sys.path.append(str(PROJECT/"work/schlieffen_v17_upper"))
from extract_stock import GAME, UnityPy, walk


def main():
    env=UnityPy.load(str(GAME/"globalgamemanagers"),str(GAME/"resources.assets"))
    resources=dict(next(obj.read().m_Container for obj in env.objects
                        if obj.type.name=="ResourceManager"))
    meshes={}
    for kind in ("44","420","1531","1557"):
        root=resources[f"parts/{kind}"].read()
        mesh=np.concatenate(list(walk(root,np.eye(3),np.zeros(3),True)))
        meshes[kind]=mesh
        print(kind,root.m_Name,len(mesh))
    np.savez_compressed(HERE/"stock_readback.npz",**meshes)


if __name__=="__main__":
    main()
