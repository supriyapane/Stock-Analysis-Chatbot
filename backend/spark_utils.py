import os
import sys

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

from pyspark.sql import SparkSession

spark = SparkSession.builder \
    .appName("StockAI") \
    .master("local[*]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("ERROR")


def load_data_from_db():
    """Load table from MySQL into Spark DataFrame via JDBC."""
    from config import DB_CONFIG
    cfg = DB_CONFIG

    jdbc_url = (
        f"jdbc:mysql://{cfg['host']}:{cfg['port']}/{cfg['database']}"
        f"?useSSL=false&allowPublicKeyRetrieval=true"
    )

    df = spark.read \
        .format("jdbc") \
        .option("url", jdbc_url) \
        .option("dbtable", cfg["table"]) \
        .option("user", cfg["user"]) \
        .option("password", cfg["password"]) \
        .option("driver", "com.mysql.cj.jdbc.Driver") \
        .load()

    return df