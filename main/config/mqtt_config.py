import paho.mqtt.client as mqtt
import ssl
from proto.generated.agent_pb2 import AgentMessage, AgentHello, AgentHeartbeat  # 生成的 pb2
import main.config.app_info as app_info

BROKER = app_info.info.mqtt_host
PORT = app_info.info.mqtt_port  # TLS 加密端口，生产环境必须用
USER_NAME = app_info.info.mqtt_username
PASSWORD = app_info.info.mqtt_password

TOPIC_UP = f"agent/{TENANT_ID}/{AGENT_ID}/up"
TOPIC_DOWN = f"agent/{TENANT_ID}/{AGENT_ID}/down"

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Connected")
        client.subscribe(TOPIC_DOWN, qos=1)
    else:
        print(f"Connect failed: {rc}")

def on_message(client, userdata, msg):
    # 收到服务端下发的 AgentMessage（包含 command / welcome 等）
    agent_msg = AgentMessage()
    agent_msg.ParseFromString(msg.payload)  # 关键：二进制反序列化
    # 根据 agent_msg.WhichOneof("body") 分发处理

client = mqtt.Client(client_id=AGENT_ID)
client.username_pw_set(USER_NAME, PASSWORD)

# TLS 配置（生产环境必须，开发可先跳过）
client.tls_set(ca_certs="ca.crt", tls_version=ssl.PROTOCOL_TLS_CLIENT)
client.tls_insecure_set(False)

client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT, keepalive=60)
client.loop_start()

# 发送 AgentHello
hello = AgentMessage(
    protocol_version="1.0",
    message_id=str(uuid.uuid4()),
    tenant_id=TENANT_ID,
    agent_id=AGENT_ID,
    body=AgentMessage(hello=AgentHello(agent_version="1.0.0", ...))  # 填充字段
)
client.publish(TOPIC_UP, hello.SerializeToString(), qos=1)  # 关键：SerializeToString