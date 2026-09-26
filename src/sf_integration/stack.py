"""시스템 스택 compose 명령 구성과 포트 확인 (docs/spec/01-stack.md 6절).

fetch·build·up·down·logs·이미지 조회는 INT-3B가 이 모듈에 더한다. 모든 compose 호출은 compose_command를 쓴다.
"""

import errno
import os
import socket
from pathlib import Path

COMPOSE_FILE = "compose.yaml"
COMPOSITION_ENV = Path(".work/composition.env")
DOTENV = ".env"

PORT_VARS = ("MQTT_HOST_PORT", "FSIM_HOST_PORT", "FOPS_HOST_PORT")

# 용도별 프로젝트 이름과 호스트 포트 (01-stack.md 6절 표).
DEMO = {"project": "smart-factory", "ports": {"MQTT_HOST_PORT": 1883, "FSIM_HOST_PORT": 8000, "FOPS_HOST_PORT": 8080}}
E2E = {"project": "sf-e2e", "ports": {"MQTT_HOST_PORT": 21883, "FSIM_HOST_PORT": 28000, "FOPS_HOST_PORT": 28080}}


def compose_command(root, project, args, composition_env=COMPOSITION_ENV):
    """`docker compose --project-directory <root> -f compose.yaml -p <project> [--env-file .env] --env-file <composition.env> <args…>`.

    `.env`는 저장소 루트에 있을 때만 넣는다. composition_env가 상대 경로면 root 기준이다.
    """
    root = Path(root)
    env_path = Path(composition_env)
    if not env_path.is_absolute():
        env_path = root / env_path
    cmd = ["docker", "compose", "--project-directory", str(root), "-f", str(root / COMPOSE_FILE), "-p", project]
    if (root / DOTENV).is_file():
        cmd += ["--env-file", str(root / DOTENV)]
    cmd += ["--env-file", str(env_path)]
    return cmd + list(args)


def compose_env(ports, base=None):
    """포트 변수를 프로세스 환경으로 준다(env 파일보다 우선). base가 없으면 현재 환경을 복사한다."""
    env = dict(os.environ if base is None else base)
    for var in PORT_VARS:
        env[var] = str(ports[var])
    return env


def port_in_use(port, host="127.0.0.1", timeout=1.0):
    """host:port에 TCP 연결이 되면 True(사용 중), 연결이 거부되면 False(비어 있음)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        code = s.connect_ex((host, int(port)))
    if code == 0:
        return True
    if code == errno.ECONNREFUSED:
        return False
    # 거부가 아닌 오류(시간 초과 등)는 비어 있다고 볼 수 없다.
    return True


def busy_ports(ports, host="127.0.0.1"):
    """사용 중인 포트 목록(입력 순서)."""
    return [p for p in ports if port_in_use(p, host)]
