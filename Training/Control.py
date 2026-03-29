import os
import time
import torch
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from kan import KAN
import deepxde as dde

# Run on CPU only
os.environ["DDE_BACKEND"] = "pytorch"
torch.set_num_threads(4) 
device = torch.device("cpu")

L, T_max = 1.0, 1.0 

# Set output folder here
output_dir = "./control_results"
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

# FDM part
def solve_fdm(mat):
    nx = 50
    dx = L / (nx - 1)
    alpha_true = 0.5 if mat == "Cu" else 0.1
    dt = 0.4 * (dx**2) / (2 * 0.5)
    nt = int(T_max / dt) + 1
    u = np.zeros((nt, nx))
    x_c = np.linspace(0, L, nx)
    u[0, :] = np.sin(np.pi * x_c / L)
    
    for n in range(nt - 1):
        a = alpha_true if mat == "Cu" else 0.05 + (0.5 - 0.05) * 0.5 * (1 + np.tanh(10 * (u[n, 1:-1] - 0.5)))
        u[n+1, 1:-1] = u[n, 1:-1] + a * dt / dx**2 * (u[n, 2:] - 2*u[n, 1:-1] + u[n, 0:-2])
    
    idx = np.linspace(0, nt-1, 50).astype(int)
    return x_c, np.linspace(0, T_max, 50), u[idx], alpha_true

# Training
def train_research(mat, m_type, noise, u_fdm_data):
    print(f"\n[RUN] {m_type} | {mat} | Шум: {noise*100}%")
    
    # alpha_var is for reverse task
    alpha_var = dde.Variable(1.1) 
    geomtime = dde.geometry.GeometryXTime(dde.geometry.Interval(0, L), dde.geometry.TimeDomain(0, T_max))
    
    def pde(x, y):
        # Training alpha_var for VO2
        if mat == "Cu": a = alpha_var
        else: a = 0.05 + (alpha_var - 0.05) * 0.5 * (1 + torch.tanh(10 * (y - 0.5)))
        return dde.grad.jacobian(y, x, i=0, j=1) - a * dde.grad.hessian(y, x, i=0, j=0)

    # 300 randomly distributed points for temperature measurements
    X, T = np.meshgrid(np.linspace(0, L, 50), np.linspace(0, T_max, 50))
    pts_all = np.vstack((X.flatten(), T.flatten())).T
    vals_all = u_fdm_data.flatten().reshape(-1, 1)
    
    obs_idx = np.random.choice(len(pts_all), 300, replace=False)
    noisy_vals = vals_all[obs_idx] * (1 + noise * np.random.randn(*vals_all[obs_idx].shape))
    
    observe_y = dde.icbc.PointSetBC(pts_all[obs_idx], noisy_vals, component=0)
    ic = dde.icbc.IC(geomtime, lambda x: np.sin(np.pi * x[:, 0:1] / L), lambda _, on_initial: on_initial)
    bc = dde.icbc.DirichletBC(geomtime, lambda x: 0, lambda _, on_boundary: on_boundary)
    
    data = dde.data.TimePDE(geomtime, pde, [bc, ic, observe_y], 1000, 200, 200, anchors=pts_all[obs_idx])

    if m_type == "PINN":
        # Approx. 1187 parameters here
        net = dde.nn.FNN([2, 32, 32, 1], "tanh", "Glorot normal")
    else:
        class KANAdapter(dde.nn.pytorch.NN):
            def __init__(self):
                super().__init__()
                # [2, 10, 1] and grid=5 for approx. 270 parameters for KAN.
                self.kan = KAN(width=[2, 10, 1], grid=5, k=3, device="cpu")
            def forward(self, x): return self.kan(x.float())
        net = KANAdapter()

    model = dde.Model(data, net)
    alpha_cb = dde.callbacks.VariableValue(alpha_var, period=100)
    
    model.compile("adam", lr=1e-3, external_trainable_variables=alpha_var)
    model.train(iterations=2000, callbacks=[alpha_cb])
    model.compile("L-BFGS")
    model.train(callbacks=[alpha_cb])
    
    u_pred = model.predict(pts_all).reshape(50, 50)
    return u_pred, alpha_cb.value, sum(p.numel() for p in net.parameters())

# Run and heat/error maps plotting
noise_levels = [0.0, 0.05, 0.15]
metrics = []

for noise in noise_levels:
    for mat in ["Cu", "VO2"]:
        x_c, t_c, u_fdm, a_true = solve_fdm(mat)
        
        u_pinn, a_hist_pinn, p_pinn = train_research(mat, "PINN", noise, u_fdm)
        u_pikan, a_hist_pikan, p_pikan = train_research(mat, "PIKAN", noise, u_fdm)
        
        # L2 loss calculation
        err_pinn = np.linalg.norm(u_fdm - u_pinn) / np.linalg.norm(u_fdm)
        err_pikan = np.linalg.norm(u_fdm - u_pikan) / np.linalg.norm(u_fdm)
        
        metrics.append([noise, mat, err_pinn, err_pikan, a_hist_pinn[-1], a_hist_pikan[-1]])
        
        suffix = f"{mat}_noise{int(noise*100)}"

        # Heatmaps
        fig, axs = plt.subplots(1, 3, figsize=(18, 5), constrained_layout=True)
        titles = ["Numerical (FDM)", "PINN Result", "PIKAN Result"]
        results = [u_fdm, u_pinn, u_pikan]
        for i in range(3):
            im = axs[i].imshow(results[i].T, extent=[0, T_max, 0, L], origin='lower', aspect='auto', cmap='magma')
            axs[i].set_title(f"{mat} {int(noise*100)}%: {titles[i]}", fontweight='bold')
        plt.colorbar(im, ax=axs, label='T')
        plt.savefig(f"{output_dir}/heatmap_{suffix}.png", dpi=200)
        plt.close()

        # Error Maps
        fig, axs = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
        for i, (res, name) in enumerate([(u_pinn, "PINN"), (u_pikan, "PIKAN")]):
            err_map = np.abs(u_fdm - res)
            im = axs[i].imshow(err_map.T, extent=[0, T_max, 0, L], origin='lower', aspect='auto', cmap='Reds')
            axs[i].set_title(f"Abs Error: {name} ({mat}, {int(noise*100)}% noise)")
        plt.colorbar(im, ax=axs)
        plt.savefig(f"{output_dir}/error_map_{suffix}.png")
        plt.close()

        # Alpha Recovery
        plt.figure(figsize=(8, 5))
        plt.plot(a_hist_pinn, 'b-', label='PINN Recovery')
        plt.plot(a_hist_pikan, 'r-', label='PIKAN Recovery')
        plt.axhline(y=a_true, color='g', linestyle='--', label='Истинное значение')
        plt.title(f"Alpha Recovery Process: {mat} (Noise {int(noise*100)}%)")
        plt.legend()
        plt.savefig(f"{output_dir}/alpha_recovery_{suffix}.png")
        plt.close()

# Store as a spreadsheet
pd.DataFrame(metrics, columns=["Noise", "Mat", "L2_PINN", "L2_PIKAN", "Alpha_PINN", "Alpha_PIKAN"]).to_csv(f"{output_dir}/metrics.csv")

print(f"\n[ГОТОВО] Все данные, карты ошибок и графики сходимости сохранены в {output_dir}")

