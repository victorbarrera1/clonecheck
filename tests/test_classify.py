from clonecheck.classify import classify


def test_classify():
    assert classify("sudo apt-get install -y libpq-dev") == "system"
    assert classify("brew install uv") == "system"
    assert classify("brew install uv", allow_system=True) is None
    assert classify("curl -fsSL https://bun.sh/install | bash") == "pipe"
    assert classify("npm run dev") == "server"
    assert classify("docker compose up") == "server"
    assert classify("docker compose up -d db") is None
    assert classify("python manage.py runserver") == "server"
    assert classify("gh auth login") == "interactive"
    assert classify("export API_KEY=<your key>") == "placeholder"
    assert classify("code .") == "editor"
    assert classify("npm ci") is None
    assert classify("npm run build") is None
    assert classify("vite build") is None
    assert classify("cd ../.. && make") is None
