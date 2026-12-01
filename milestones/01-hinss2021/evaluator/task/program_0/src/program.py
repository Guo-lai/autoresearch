"""Starter candidate: resting-state re-centering (the line every new method must beat).

Protocol (task.md): reset -> load (chunked arrays) -> fit -> predict, one test window per call.
Each session's covariances are whitened by the Riemannian mean of that session's own
resting-state windows; tangent space at the training mean; logistic regression.
BLAS is pinned to one thread before numpy loads: the container shares the CPUs with the evaluator's
built-in lines, and with the default thread count fit ran over 100 times slower and timed out.
"""

import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"

import base64
import warnings

import numpy as np

warnings.filterwarnings("ignore")

_state = {}


def _covariances(x):
    from pyriemann.estimation import Covariances

    return Covariances(estimator="oas").fit_transform(np.asarray(x, dtype=np.float64))


def _array(name):
    entry = _state["arrays"][name]
    if len(entry["parts"]) != entry["n_parts"]:
        raise ValueError(f"array {name} is incomplete")
    return np.frombuffer(b"".join(entry["parts"]), dtype=np.dtype(entry["dtype"])).reshape(entry["shape"])


def _fit(meta):
    from pyriemann.geometry.base import invsqrtm
    from pyriemann.geometry.mean import mean_riemann
    from pyriemann.tangentspace import TangentSpace
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    w_train = invsqrtm(mean_riemann(_covariances(_array("train_rest"))))
    w_test = invsqrtm(mean_riemann(_covariances(_array("test_rest"))))
    model = make_pipeline(TangentSpace(metric="riemann"), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(w_train @ _covariances(_array("train_x")) @ w_train, _array("train_y"))
    _state.update(model=model, w_test=w_test)
    _state["arrays"].clear()


def handle(request):
    op = request["op"]
    if op == "reset":
        _state.clear()
        _state["arrays"] = {}
        return {"ok": True}
    if op == "load":
        entry = _state["arrays"].setdefault(
            request["name"],
            {"dtype": request["dtype"], "shape": request["shape"], "n_parts": request["n_parts"], "parts": []},
        )
        if request["part"] != len(entry["parts"]):
            raise ValueError("array parts must arrive in order")
        entry["parts"].append(base64.b64decode(request["data"]))
        return {"ok": True}
    if op == "fit":
        _fit(request["meta"])
        return {"ok": True}
    if op == "predict":
        x = np.frombuffer(base64.b64decode(request["x"]), dtype=np.float32).reshape(request["shape"])
        cov = _state["w_test"] @ _covariances(x[None]) @ _state["w_test"]
        return {"proba": [float(p) for p in _state["model"].predict_proba(cov)[0]]}
    raise ValueError(f"unknown op {op!r}")
