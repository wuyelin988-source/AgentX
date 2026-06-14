"""
Config module unit tests
"""
import os
import tempfile
import config

class TestConfig:

    def test_load_dotenv_no_crash(self):
        config.load_dotenv()
        assert True

    def test_backend_port(self):
        assert config.BACKEND_PORT == 18721

    def test_init_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            config.init_dirs(tmp)
            assert os.path.isdir(os.path.join(tmp, "workspace"))
            assert os.path.isdir(os.path.join(tmp, "skills", "builtin"))
            assert os.path.isdir(os.path.join(tmp, "memory"))

    def test_defaults_positive(self):
        assert config.MAX_CRAFT_ROUNDS > 0
        assert config.MAX_CRAFT_SECONDS > 0
        assert config.MAX_REPEAT_FAILURES > 0
