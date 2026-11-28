import numpy as np
import matplotlib.pyplot as plt
from sklearn.datasets import make_classification
from sklearn.linear_model import Perceptron

X, y = make_classification(n_samples=100, n_features=2, n_informative=2,
                           n_redundant=0, n_clusters_per_class=1, random_state=42)
p = Perceptron(max_iter=100, random_state=42)
p.fit(X, y)

x_min, x_max = X[:, 0].min()-1, X[:, 0].max()+1
y_min, y_max = X[:, 1].min()-1, X[:, 1].max()+1
xx, yy = np.meshgrid(np.arange(x_min, x_max, 0.02), np.arange(y_min, y_max, 0.02))
Z = p.predict(np.c_[xx.ravel(), yy.ravel()]).reshape(xx.shape)

plt.figure(figsize=(10, 8))
plt.contourf(xx, yy, Z, alpha=0.3, cmap=plt.cm.coolwarm)
plt.scatter(X[:, 0], X[:, 1], c=y, cmap=plt.cm.coolwarm, edgecolors='k', s=60)
w = p.coef_[0]; b = p.intercept_[0]
plt.plot([x_min, x_max], [-(w[0]*x_min+b)/w[1], -(w[0]*x_max+b)/w[1]], 'k--', lw=2, label='Decision Boundary')
print(f"Weights: {w}, Bias: {b}")
print(f"Line equation: y = {(-w[0]/w[1]):.2f}x + {(-b/w[1]):.2f}")
plt.xlabel('Feature 1'); plt.ylabel('Feature 2')
plt.title('Perceptron Decision Boundary'); plt.legend()
plt.show()
