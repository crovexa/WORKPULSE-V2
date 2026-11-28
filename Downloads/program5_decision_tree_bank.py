import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, plot_tree
from sklearn.metrics import accuracy_score, precision_score, classification_report
import matplotlib.pyplot as plt

df = pd.read_csv('bank-additional-full.csv', sep=';')
df['y'] = df['y'].map({'yes': 1, 'no': 0})
numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
X = df[numeric_cols[:-1]]
y = df['y']

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42)
dt = DecisionTreeClassifier(max_depth=5, criterion='entropy', random_state=42)
dt.fit(X_train, y_train)
y_pred = dt.predict(X_test)

acc = accuracy_score(y_test, y_pred)
prec = precision_score(y_test, y_pred)
print(f"Accuracy: {acc:.4f}")
print(f"Precision: {prec:.4f}")
print(f"\nClassification Report:\n{classification_report(y_test, y_pred)}")

feat_imp = sorted(zip(X.columns, dt.feature_importances_), key=lambda x: x[1], reverse=True)
print("\nTop 5 Features:")
for name, imp in feat_imp[:5]:
    print(f"  {name}: {imp:.4f}")

plt.figure(figsize=(20, 12))
plot_tree(dt, filled=True, feature_names=X.columns.tolist(), rounded=True, max_depth=3)
plt.title('Decision Tree (Bank Marketing)')
plt.show()
