import os
import unittest
from unittest.mock import patch

from database.db import get_db_config


class DatabaseConfigTests(unittest.TestCase):
    @patch("database.db.load_env_file")
    @patch.dict(
        os.environ,
        {
            "DB_HOST": "",
            "DB_PORT": "",
            "DB_USER": "",
            "DB_PASSWORD": "",
            "DB_NAME": "",
            "MYSQLHOST": "railway-mysql",
            "MYSQLPORT": "3307",
            "MYSQLUSER": "railway-user",
            "MYSQLPASSWORD": "railway-password",
            "MYSQLDATABASE": "railway-database",
        },
    )
    def test_reads_railway_mysql_variables(self, _load_env_file):
        self.assertEqual(
            get_db_config(),
            {
                "host": "railway-mysql",
                "port": 3307,
                "user": "railway-user",
                "password": "railway-password",
                "database": "railway-database",
            },
        )

    @patch("database.db.load_env_file")
    @patch.dict(
        os.environ,
        {
            "DB_HOST": "configured-host",
            "DB_PORT": "3308",
            "DB_USER": "configured-user",
            "DB_PASSWORD": "configured-password",
            "DB_NAME": "configured-database",
            "MYSQLHOST": "railway-mysql",
            "MYSQLPORT": "3307",
            "MYSQLUSER": "railway-user",
            "MYSQLPASSWORD": "railway-password",
            "MYSQLDATABASE": "railway-database",
        },
    )
    def test_db_variables_take_precedence(self, _load_env_file):
        self.assertEqual(
            get_db_config(),
            {
                "host": "configured-host",
                "port": 3308,
                "user": "configured-user",
                "password": "configured-password",
                "database": "configured-database",
            },
        )


if __name__ == "__main__":
    unittest.main()
