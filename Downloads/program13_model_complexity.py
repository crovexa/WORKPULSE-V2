import numpy as np
import matplotlib.pyplot as plt
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense
from tensorflow.keras.optimizers import Adam

X, y = make_classification(n_samples=500, n_features=10, random_state=42)
y = y.reshape(-1, 1)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train); X_test = scaler.transform(X_test)

hidden_sizes = [2, 4, 8, 16, 32, 64, 128, 256]
train_errors, test_errors = [], []

for size in hidden_sizes:
    model = Sequential([Dense(size, activation='relu', input_shape=(10,)), Dense(size, activation='relu'), Dense(1, activation='sigmoid')])
    model.compile(optimizer=Adam(0.001), loss='binary_crossentropy', metrics=['accuracy'])
    history = model.fit(X_train, y_train, epochs=30, batch_size=32, validation_data=(X_test, y_test), verbose=0)
    train_acc = history.history['accuracy'][-1]; test_acc = history.history['val_accuracy'][-1]
    train_errors.append(1 - train_acc); test_errors.append(1 - test_acc)
    print(f"Hidden size={size:3d}  Train err={1-train_acc:.4f}  Test err={1-test_acc:.4f}  Gap={test_acc-train_acc:+.4f}")

plt.figure(figsize=(10, 6))
plt.plot(hidden_sizes, train_errors, 'bo-', label='Training Error', linewidth=2)
plt.plot(hidden_sizes, test_errors, 'rs--', label='Test Error', linewidth=2)
plt.xlabel('Hidden Layer Size (Complexity)'); plt.ylabel('Error Rate')
plt.title('Model Complexity: Underfitting vs Overfitting')
plt.legend(); plt.grid(True, alpha=0.3); plt.xscale('log')
best_idx = np.argmin(test_errors)
plt.axvline(x=hidden_sizes[best_idx], color='g', linestyle=':', alpha=0.7)
plt.text(hidden_sizes[best_idx], 0.02, ' Sweet Spot', fontsize=10, color='green')
plt.show()
