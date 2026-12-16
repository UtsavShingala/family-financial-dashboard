"""The two small recurrent networks of the Forecast lab, and how they are trained.

Small on purpose: 16 units on about a thousand days. A bigger one would learn those days by
heart. Several seeds are averaged, because one network's luck with its starting weights is as big
as the differences being measured. Training stops when the last 15% of the past (held out, and
never the days being forecast) stops improving.

Needs torch (the `forecast` extra); nothing else in the app imports this module.
"""

import numpy as np
import torch
from torch import nn

HIDDEN = 16
SEEDS = (1, 2, 3)
MAX_EPOCHS = 200
PATIENCE = 20
RATE = 0.01
DECAY = 1e-4
HELD_OUT = 0.15
THREADS = 4


class Recurrent(nn.Module):
    def __init__(self, kind: str, inputs: int) -> None:
        super().__init__()
        cell = {"lstm": nn.LSTM, "gru": nn.GRU}[kind]
        self.cell = cell(inputs, HIDDEN, batch_first=True)
        self.out = nn.Linear(HIDDEN, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        y, _ = self.cell(x)
        return self.out(y[:, -1]).squeeze(-1)


def _loss(task: str, out: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    if task == "variance":  # `out` is the log variance; the same loss the test is scored on
        return (out + y * y * torch.exp(-out)).mean()
    return ((out - y) ** 2).mean()


def fit_predict(
    kind: str, task: str, x: np.ndarray, y: np.ndarray, x_new: np.ndarray, seeds=SEEDS
) -> np.ndarray:
    """Train on (x, y), in date order, and answer for x_new. Returns the seeds' average."""
    torch.set_num_threads(THREADS)
    cut = int(len(y) * (1 - HELD_OUT))
    tx, ty = torch.tensor(x, dtype=torch.float32), torch.tensor(y, dtype=torch.float32)
    tn = torch.tensor(x_new, dtype=torch.float32)
    answers = []
    for seed in seeds:
        torch.manual_seed(seed)
        net = Recurrent(kind, x.shape[2])
        if task == "variance":  # start from "every day is an average day"
            nn.init.constant_(net.out.bias, float(np.log((y[:cut] ** 2).mean() + 1e-9)))
        else:
            nn.init.constant_(net.out.bias, float(y[:cut].mean()))
        opt = torch.optim.AdamW(net.parameters(), lr=RATE, weight_decay=DECAY)
        best, state, waited = float("inf"), None, 0
        for _ in range(MAX_EPOCHS):
            net.train()
            opt.zero_grad()
            _loss(task, net(tx[:cut]), ty[:cut]).backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            net.eval()
            with torch.no_grad():
                held = float(_loss(task, net(tx[cut:]), ty[cut:]))
            if held < best - 1e-5:
                best, waited = held, 0
                state = {k: v.clone() for k, v in net.state_dict().items()}
            else:
                waited += 1
                if waited >= PATIENCE:
                    break
        if state is not None:
            net.load_state_dict(state)
        net.eval()
        with torch.no_grad():
            answers.append(net(tn).numpy())
    return np.mean(answers, axis=0).astype(float)
