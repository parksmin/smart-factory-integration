import socket

from sf_integration import stack


def test_compose_argument_order(tmp_path):
    root = tmp_path
    cmd = stack.compose_command(root, "sf-e2e", ["config", "-q"])
    assert cmd == [
        "docker", "compose",
        "--project-directory", str(root),
        "-f", str(root / "compose.yaml"),
        "-p", "sf-e2e",
        "--env-file", str(root / ".work" / "composition.env"),
        "config", "-q",
    ]
    (root / ".env").write_text("DB_USER=x\n")
    cmd = stack.compose_command(root, "smart-factory", ["up", "-d"])
    i = cmd.index("-p")
    assert cmd[i + 1] == "smart-factory"
    assert cmd[i + 2:] == [
        "--env-file", str(root / ".env"),
        "--env-file", str(root / ".work" / "composition.env"),
        "up", "-d",
    ]
    # 모든 요소가 문자열(shell 문자열을 만들지 않는다)
    assert all(isinstance(a, str) for a in cmd)


def test_compose_env_ports():
    env = stack.compose_env(stack.E2E["ports"], base={"PATH": "/bin", "MQTT_HOST_PORT": "1"})
    assert env == {"PATH": "/bin", "MQTT_HOST_PORT": "21883", "FSIM_HOST_PORT": "28000", "FOPS_HOST_PORT": "28080"}
    env = stack.compose_env(stack.DEMO["ports"], base={})
    assert env == {"MQTT_HOST_PORT": "1883", "FSIM_HOST_PORT": "8000", "FOPS_HOST_PORT": "8080"}
    assert stack.DEMO["project"] == "smart-factory" and stack.E2E["project"] == "sf-e2e"


def test_port_in_use_detected():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    port = s.getsockname()[1]
    try:
        assert stack.port_in_use(port)
        assert stack.busy_ports([port]) == [port]
    finally:
        s.close()
    # 닫은 뒤에는 연결이 거부된다
    assert not stack.port_in_use(port)
    assert stack.busy_ports([port]) == []
