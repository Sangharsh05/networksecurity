import os
import sys

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, AdaBoostClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import GridSearchCV
from sklearn.tree import DecisionTreeClassifier

from networksecurity.entity.artifact_entity import DataTransformationArtifact, ModelTrainerArtifact
from networksecurity.entity.config_entity import ModelTrainerConfig
from networksecurity.exception.exception import NetworkSecurityException
from networksecurity.logging.logger import logging
from networksecurity.utils.main_utils.utils import load_numpy_array_data, load_object, save_object
from networksecurity.utils.ml_utils.metric.classification_metric import get_classification_score
from networksecurity.utils.ml_utils.model.estimator import NetworkModel


class ModelTrainer:
    def __init__(self, model_trainer_config: ModelTrainerConfig,
                 data_transformation_artifact: DataTransformationArtifact):
        self.model_trainer_config = model_trainer_config
        self.data_transformation_artifact = data_transformation_artifact

    def _track_metrics(self, model, metrics):
        """Log to MLflow only when the caller explicitly configures a tracking URI."""
        if os.getenv("MLFLOW_TRACKING_URI"):
            import mlflow
            with mlflow.start_run():
                mlflow.log_metrics({"f1": metrics.f1_score,
                                    "precision": metrics.precision_score,
                                    "recall": metrics.recall_score})
                mlflow.sklearn.log_model(model, "model")

    def train_model(self, x_train, y_train, x_test, y_test):
        candidates = {
            "Random Forest": (RandomForestClassifier(random_state=42, n_jobs=-1),
                              {"n_estimators": [80, 160], "max_depth": [None, 20]}),
            "Decision Tree": (DecisionTreeClassifier(random_state=42),
                              {"max_depth": [None, 10, 20]}),
            "Gradient Boosting": (GradientBoostingClassifier(random_state=42),
                                  {"n_estimators": [80, 160], "learning_rate": [0.05, 0.1]}),
            "Logistic Regression": (LogisticRegression(max_iter=1000), {"C": [0.1, 1.0]}),
            "AdaBoost": (AdaBoostClassifier(random_state=42),
                         {"n_estimators": [80, 160], "learning_rate": [0.05, 0.1]}),
        }
        reports = {}
        fitted = {}
        for name, (model, params) in candidates.items():
            search = GridSearchCV(model, params, cv=3, scoring="f1", n_jobs=-1)
            search.fit(x_train, y_train)
            fitted[name] = search.best_estimator_
            reports[name] = accuracy_score(y_test, search.best_estimator_.predict(x_test))
            logging.info("%s best params=%s test accuracy=%.4f", name, search.best_params_, reports[name])

        best_name = max(reports, key=reports.get)
        best_model = fitted[best_name]
        train_metrics = get_classification_score(y_train, best_model.predict(x_train))
        test_metrics = get_classification_score(y_test, best_model.predict(x_test))
        self._track_metrics(best_model, test_metrics)

        preprocessor = load_object(self.data_transformation_artifact.transformed_object_file_path)
        model_bundle = NetworkModel(preprocessor=preprocessor, model=best_model)
        os.makedirs(os.path.dirname(self.model_trainer_config.trained_model_file_path), exist_ok=True)
        save_object(self.model_trainer_config.trained_model_file_path, model_bundle)
        save_object("final_model/model.pkl", best_model)
        logging.info("Selected %s; test metrics=%s", best_name, test_metrics)
        return ModelTrainerArtifact(self.model_trainer_config.trained_model_file_path,
                                    train_metrics, test_metrics)

    def initiate_model_trainer(self) -> ModelTrainerArtifact:
        try:
            train = load_numpy_array_data(self.data_transformation_artifact.transformed_train_file_path)
            test = load_numpy_array_data(self.data_transformation_artifact.transformed_test_file_path)
            return self.train_model(train[:, :-1], train[:, -1], test[:, :-1], test[:, -1])
        except Exception as e:
            raise NetworkSecurityException(e, sys) from e
