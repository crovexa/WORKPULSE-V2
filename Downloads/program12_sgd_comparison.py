import numpy as np
import matplotlib.pyplot as plt
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense
from tensorflow.keras.optimizers import SGD

X, y = make_classification(n_samples=1000, n_features=10, random_state=42)
y = y.reshape(-1, 1)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train); X_test = scaler.transform(X_test)

def build_model():
    return Sequential([Dense(16, activation='relu', input_shape=(10,)), Dense(16, activation='relu'), Dense(1, activation='sigmoid')])

model_sgd = build_model()
model_sgd.compile(optimizer=SGD(learning_rate=0.01, momentum=0.0), loss='binary_crossentropy', metrics=['accuracy'])
h_sgd = model_sgd.fit(X_train, y_train, epochs=30, batch_size=32, validation_data=(X_test, y_test), verbose=0)

model_mom = build_model()
model_mom.compile(optimizer=SGD(learning_rate=0.01, momentum=0.9), loss='binary_crossentropy', metrics=['accuracy'])
h_mom = model_mom.fit(X_train, y_train, epochs=30, batch_size=32, validation_data=(X_test, y_test), verbose=0)

print(f"{'Optimizer':20} {'Train Acc':12} {'Test Acc':12} {'Epochs to 90%':16}")
print("-" * 60)
def first_epoch(hist):
    return next((i+1 for i,a in enumerate(hist['accuracy']) if a>=0.9), 'Never')
print(f"{'SGD (momentum=0)':20} {h_sgd.history['accuracy'][-1]:12.4f} {h_sgd.history['val_accuracy'][-1]:12.4f} {str(first_epoch(h_sgd.history)):>16}")
print(f"{'SGD (momentum=0.9)':20} {h_mom.history['accuracy'][-1]:12.4f} {h_mom.history['val_accuracy'][-1]:12.4f} {str(first_epoch(h_mom.history)):>16}")

plt.figure(figsize=(12, 4))
plt.subplot(121)
plt.plot(h_sgd.history['loss'], 'b-', label='SGD Loss')
plt.plot(h_mom.history['loss'], 'r-', label='SGD+Momentum Loss')
plt.xlabel('Epoch'); plt.ylabel('Loss'); plt.legend(); plt.grid(True)
plt.title('Training Loss Comparison')
plt.subplot(122)
plt.plot(h_sgd.history['accuracy'], 'b-', label='SGD Acc')
plt.plot(h_mom.history['accuracy'], 'r-', label='SGD+Momentum Acc')
plt.xlabel('Epoch'); plt.ylabel('Accuracy'); plt.legend(); plt.grid(True)
plt.title('Training Accuracy Comparison')
plt.tight_layout(); plt.show()
