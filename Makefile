.PHONY: help test boot status handshake checker text deploy run-boot run-status tail-boot kill install uninstall restart service-status service-logs check-spi enable-spi install-local uninstall-local restart-local service-status-local service-logs-local

PI_HOST ?= openclaw_pi
REMOTE_BASE ?= ~
SERVICE_NAME ?= openclaw-pi-screen.service
REMOTE_DIR ?= ~/openclaw-pi-screen

help:
	@echo "Targets:"
	@echo "  test           Run all python unit tests (local)"
	@echo "  boot           Run boot demo locally (requires hardware if on Pi)"
	@echo "  status         Run status demo locally (requires hardware if on Pi)"
	@echo "  handshake      Run handshake demo locally (requires hardware if on Pi)"
	@echo "  checker        Run checker demo locally (requires hardware if on Pi)"
	@echo "  text           Run text demo locally (requires hardware if on Pi)"
	@echo "  deploy         Deploy IoT screen test to PI_HOST (default: openclaw_pi)"
	@echo "  install        Install + enable systemd service on PI_HOST"
	@echo "  uninstall      Disable + remove systemd service from PI_HOST"
	@echo "  restart        Restart systemd service on PI_HOST"
	@echo "  service-status Show systemd status for the service on PI_HOST"
	@echo "  service-logs   Follow service logs on PI_HOST"
	@echo "  install-local  Install + enable systemd service on current Pi"
	@echo "  uninstall-local Disable + remove local service"
	@echo "  restart-local  Restart local service"
	@echo "  service-status-local Show local systemd status"
	@echo "  service-logs-local Follow local service logs"
	@echo "  run-boot       Restart and run boot demo on PI_HOST (nohup)"
	@echo "  run-status     Restart and run status demo on PI_HOST (nohup)"
	@echo "  tail-boot      Tail Pi boot log"
	@echo "  kill           Kill main.py on PI_HOST"
	@echo "  check-spi      Check whether SPI (/dev/spidev0.0) is enabled on PI_HOST"
	@echo "  enable-spi     Enable SPI (dtparam=spi=on) on PI_HOST and reboot"
	@echo ""
	@echo "Vars:"
	@echo "  PI_HOST=openclaw_pi  REMOTE_BASE=~  REMOTE_DIR=~/openclaw-pi-screen"
	@echo "  SERVICE_NAME=openclaw-pi-screen.service"
	@echo ""

test:
	PYTHONPATH=src python3 -m unittest discover -v

boot:
	PYTHONPATH=src python3 main.py --demo boot

status:
	PYTHONPATH=src python3 main.py --demo status

handshake:
	PYTHONPATH=src python3 main.py --demo handshake

checker:
	PYTHONPATH=src python3 main.py --demo checker

text:
	PYTHONPATH=src python3 main.py --demo text

deploy:
	bash deploy_to_pi.sh $(PI_HOST) $(REMOTE_DIR)

check-spi:
	ssh $(PI_HOST) 'ls -la /dev/spidev0.0 >/dev/null 2>&1 && echo SPI_OK || echo SPI_MISSING'

enable-spi:
	ssh $(PI_HOST) 'CFG=""; if [ -f /boot/firmware/config.txt ]; then CFG=/boot/firmware/config.txt; else CFG=/boot/config.txt; fi; if ! grep -q "^dtparam=spi=on" "$$CFG"; then echo "dtparam=spi=on" | sudo tee -a "$$CFG" >/dev/null; fi; echo "SPI_ENABLED_IN:$${CFG}"; echo "REBOOTING"; sudo reboot || true'

install: deploy
	@ssh $(PI_HOST) 'python3 -c "import spidev" >/dev/null 2>&1 || (echo "ERROR: python3-spidev missing. Install: sudo apt-get install -y python3-spidev" >&2; exit 2)'
	@ssh $(PI_HOST) 'ls -la /dev/spidev0.0 >/dev/null 2>&1 || (echo "SPI not enabled: enabling dtparam=spi=on and rebooting..." >&2; CFG=""; if [ -f /boot/firmware/config.txt ]; then CFG=/boot/firmware/config.txt; else CFG=/boot/config.txt; fi; if ! grep -q "^dtparam=spi=on" "$$CFG"; then echo "dtparam=spi=on" | sudo tee -a "$$CFG" >/dev/null; fi; sudo reboot || true; exit 3)'
	@sed -E 's#WorkingDirectory=.*#WorkingDirectory=$(REMOTE_DIR)#; s#/opt/openclaw-pi-screen#$(REMOTE_DIR)#g; s/--backend (auto|gpio|spi)//' openclaw-pi-screen.service > /tmp/$(SERVICE_NAME)
	scp /tmp/$(SERVICE_NAME) $(PI_HOST):/tmp/$(SERVICE_NAME)
	ssh $(PI_HOST) 'sudo mv /tmp/$(SERVICE_NAME) /etc/systemd/system/$(SERVICE_NAME) && sudo systemctl daemon-reload && sudo systemctl reset-failed $(SERVICE_NAME) || true && sudo systemctl enable $(SERVICE_NAME) && sudo systemctl restart $(SERVICE_NAME)'

uninstall:
		ssh $(PI_HOST) 'sudo systemctl disable --now $(SERVICE_NAME) || true; sudo rm -f /etc/systemd/system/$(SERVICE_NAME); sudo systemctl daemon-reload'

restart:
	ssh $(PI_HOST) 'sudo systemctl restart $(SERVICE_NAME) && sudo systemctl --no-pager -l status $(SERVICE_NAME) || true'

service-status:
	ssh $(PI_HOST) 'sudo systemctl status --no-pager -l $(SERVICE_NAME) || true'

service-logs:
	ssh $(PI_HOST) 'sudo journalctl -u $(SERVICE_NAME) -f -n 80'

install-local:
	@python3 -c "import spidev" >/dev/null 2>&1 || (echo "ERROR: python3-spidev missing. Install: sudo apt-get install -y python3-spidev" >&2; exit 2)
	@ls -la /dev/spidev0.0 >/dev/null 2>&1 || (echo "ERROR: /dev/spidev0.0 不存在。请先启用 SPI 并重启。" >&2; exit 3)
	@WORKDIR="$$PWD"; sed -E "s#WorkingDirectory=.*#WorkingDirectory=$$WORKDIR#; s#/opt/openclaw-pi-screen#$$WORKDIR#g; s/--backend (auto|gpio|spi)//" openclaw-pi-screen.service > /tmp/$(SERVICE_NAME)
	@sudo mv /tmp/$(SERVICE_NAME) /etc/systemd/system/$(SERVICE_NAME)
	@sudo systemctl daemon-reload
	@sudo systemctl reset-failed $(SERVICE_NAME) >/dev/null 2>&1 || true
	@sudo systemctl enable $(SERVICE_NAME)
	@sudo systemctl restart $(SERVICE_NAME)
	@sudo systemctl --no-pager -l status $(SERVICE_NAME) | sed -n '1,20p'

uninstall-local:
	@sudo systemctl disable --now $(SERVICE_NAME) >/dev/null 2>&1 || true
	@sudo rm -f /etc/systemd/system/$(SERVICE_NAME)
	@sudo systemctl daemon-reload

restart-local:
	@sudo systemctl restart $(SERVICE_NAME)
	@sudo systemctl --no-pager -l status $(SERVICE_NAME) | sed -n '1,20p'

service-status-local:
	@sudo systemctl status --no-pager -l $(SERVICE_NAME) || true

service-logs-local:
	@sudo journalctl -u $(SERVICE_NAME) -f -n 80

kill:
	# Anchor to the process argv0 so we don't accidentally match the ssh remote shell
	# (which contains the entire command string including "python3 ... main.py").
	ssh $(PI_HOST) 'sudo systemctl stop $(SERVICE_NAME) >/dev/null 2>&1 || true; pkill -f "^python3 .*main.py" || true'

run-boot: deploy
	# If the systemd service is enabled with Restart=always, pkill alone will race with systemd and can cause "GPIO busy".
	ssh $(PI_HOST) 'sudo systemctl stop $(SERVICE_NAME) >/dev/null 2>&1 || true; pkill -f "^python3 .*main.py" || true; /usr/bin/python3 -c "import RPi.GPIO as GPIO; GPIO.setwarnings(False); GPIO.setmode(GPIO.BCM); GPIO.cleanup()" >/dev/null 2>&1 || true; nohup python3 $(REMOTE_DIR)/main.py --demo boot  >/tmp/main_boot.log 2>&1 & echo STARTED:$$!'

run-status: deploy
	ssh $(PI_HOST) 'sudo systemctl stop $(SERVICE_NAME) >/dev/null 2>&1 || true; pkill -f "^python3 .*main.py" || true; /usr/bin/python3 -c "import RPi.GPIO as GPIO; GPIO.setwarnings(False); GPIO.setmode(GPIO.BCM); GPIO.cleanup()" >/dev/null 2>&1 || true; nohup python3 $(REMOTE_DIR)/main.py --demo status  >/tmp/main_status.log 2>&1 & echo STARTED:$$!'

tail-boot:
	ssh $(PI_HOST) 'tail -n 80 /tmp/main_boot.log 2>/dev/null || true'
