import numpy as np
import matplotlib.pyplot as plt

def step(x): return np.where(x >= 0, 1, 0)
def sigmoid(x): return 1 / (1 + np.exp(-x))
def tanh(x): return np.tanh(x)
def relu(x): return np.maximum(0, x)

x = np.linspace(-10, 10, 1000)
y_step = step(x); y_sigmoid = sigmoid(x); y_tanh = tanh(x); y_relu = relu(x)

plt.figure(figsize=(14, 10))
functions = [('Step', y_step), ('Sigmoid', y_sigmoid), ('Tanh', y_tanh), ('ReLU', y_relu)]
for i, (name, y_vals) in enumerate(functions, 1):
    plt.subplot(2, 2, i)
    plt.plot(x, y_vals, 'b-', linewidth=2)
    plt.axhline(y=0, color='gray', linestyle='--', alpha=0.5)
    plt.axvline(x=0, color='gray', linestyle='--', alpha=0.5)
    plt.title(f'{name} Activation'); plt.xlabel('Input'); plt.ylabel('Output'); plt.grid(True, alpha=0.3)
    plt.ylim(-1.5, 1.5) if name != 'ReLU' else plt.ylim(-1, 5)
    print(f"\n{name}:")
    print(f"  Output range: [{y_vals.min():.2f}, {y_vals.max():.2f}]")
    print(f"  Differentiable: {'No' if name == 'Step' else 'Yes'}")
    if name != 'Step':
        print(f"  Derivative: {'σ(x)*(1-σ(x))' if name=='Sigmoid' else '1-tanh²(x)' if name=='Tanh' else '0 if x<0, 1 if x>0'}")

plt.tight_layout(); plt.show()
