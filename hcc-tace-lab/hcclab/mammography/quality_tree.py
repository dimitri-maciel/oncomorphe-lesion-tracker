"""Evaluate the frozen numeric quality forest without training dependencies."""
import numpy as np
from scipy.special import expit


def predict(x,model):
    x=np.asarray(x,dtype=np.float64)
    if x.ndim!=2 or x.shape[1]!=model["features"] or not np.isfinite(x).all():
        raise ValueError("Unexpected quality feature geometry or values.")
    result=np.full(len(x),model["baseline"],dtype=np.float64)
    for tree in model["trees"]:
        nodes={key:np.asarray(values) for key,values in tree.items()}
        selected=np.zeros(len(x),dtype=int)
        for _ in range(len(nodes["leaf"])+1):
            active=np.flatnonzero(~nodes["leaf"][selected].astype(bool))
            if not len(active):
                break
            current=selected[active]
            value=x[active,nodes["feature"][current]]
            left=value<=nodes["threshold"][current]
            selected[active]=np.where(left,nodes["left"][current],nodes["right"][current])
            if (selected<0).any() or (selected>=len(nodes["leaf"])).any():
                raise ValueError("Invalid quality tree reference.")
        else:
            raise ValueError("The quality tree does not terminate.")
        result+=nodes["value"][selected]
    link=model.get("link","identity")
    if link not in {"identity","logistic"}:
        raise ValueError("Unsupported quality forest link.")
    return np.clip(expit(result) if link=="logistic" else result,1e-7,1-1e-7)
