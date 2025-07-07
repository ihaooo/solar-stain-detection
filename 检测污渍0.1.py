import os
import ujson
import aicube
import time
import math
import _thread
import gc
from machine import FPIOA, I2C
from libs.PipeLine import ScopedTiming
from libs.Utils import *
from media.sensor import *
from media.display import *
from media.media import *
import nncase_runtime as nn
import ulab.numpy as np
import image

# ================== 系统配置 ==================
display_mode = "lcd"
if display_mode == "lcd":
    DISPLAY_WIDTH = ALIGN_UP(800, 16)
    DISPLAY_HEIGHT = 480
else:
    DISPLAY_WIDTH = ALIGN_UP(1920, 16)
    DISPLAY_HEIGHT = 1080

OUT_RGB888P_WIDTH = ALIGN_UP(1280, 16)
OUT_RGB888P_HEIGH = 720

root_path = "/sdcard/mp_deployment_source/"
config_path = root_path + "deploy_config.json"
debug_mode = 1

# ================== OLED配置 ==================
OLED_ADDR = 0x3C
oled_present = False
i2c = None
frame_count = 0
shared_data = {
    'pressure': None,
    'temperature': None,
    'frame_count': 0,
    'highest_priority': 5,
    'highest_stain': "无污渍",
    'system_status': "运行中"
}
shared_lock = _thread.allocate_lock()

# ================== BMP280配置 ==================
BMP280_ADDR = 0x76
bmp280_present = False
bmp280_read_interval = 60
current_frame = 0
last_valid_pressure = None
last_valid_temperature = None
error_count = 0
MAX_ERROR_COUNT = 10

# BMP280校准参数
digT1 = 0
digT2 = 0
digT3 = 0
digP1 = 0
digP2 = 0
digP3 = 0
digP4 = 0
digP5 = 0
digP6 = 0
digP7 = 0
digP8 = 0
digP9 = 0

# ================== 污渍类型配置 ==================
STAIN_PRIORITY = {
    "Droppings": 1,
    "Leaves": 2,
    "Branch": 3,
    "Paper": 4
}

CLEANING_ADVICE = {
    "Droppings": "立即清洁！具有腐蚀性",
    "Leaves": "尽快清理，避免堆积",
    "Branch": "中等优先级，可安排清理",
    "Paper": "低优先级，最后处理"
}

PRIORITY_COLORS = {
    1: (255, 0, 0),
    2: (255, 165, 0),
    3: (255, 255, 0),
    4: (0, 255, 0)
}

# ================== OLED字体 ==================
# 自定义字体 (6x8像素，适合小屏幕)
FONT_6X8 = [
    [0x00, 0x00, 0x00, 0x00, 0x00, 0x00],  # Space
    [0x00, 0x00, 0x5F, 0x00, 0x00, 0x00],  # !
    [0x00, 0x07, 0x00, 0x07, 0x00, 0x00],  # "
    [0x14, 0x7F, 0x14, 0x7F, 0x14, 0x00],  # #
    [0x24, 0x2A, 0x7F, 0x2A, 0x12, 0x00],  # $
    [0x23, 0x13, 0x08, 0x64, 0x62, 0x00],  # %
    [0x36, 0x49, 0x55, 0x22, 0x50, 0x00],  # &
    [0x00, 0x05, 0x03, 0x00, 0x00, 0x00],  # '
    [0x00, 0x1C, 0x22, 0x41, 0x00, 0x00],  # (
    [0x00, 0x41, 0x22, 0x1C, 0x00, 0x00],  # )
    [0x14, 0x08, 0x3E, 0x08, 0x14, 0x00],  # *
    [0x08, 0x08, 0x3E, 0x08, 0x08, 0x00],  # +
    [0x00, 0x50, 0x30, 0x00, 0x00, 0x00],  # ,
    [0x08, 0x08, 0x08, 0x08, 0x08, 0x00],  # -
    [0x00, 0x60, 0x60, 0x00, 0x00, 0x00],  # .
    [0x20, 0x10, 0x08, 0x04, 0x02, 0x00],  # /
    [0x3E, 0x51, 0x49, 0x45, 0x3E, 0x00],  # 0
    [0x00, 0x42, 0x7F, 0x40, 0x00, 0x00],  # 1
    [0x42, 0x61, 0x51, 0x49, 0x46, 0x00],  # 2
    [0x21, 0x41, 0x45, 0x4B, 0x31, 0x00],  # 3
    [0x18, 0x14, 0x12, 0x7F, 0x10, 0x00],  # 4
    [0x27, 0x45, 0x45, 0x45, 0x39, 0x00],  # 5
    [0x3C, 0x4A, 0x49, 0x49, 0x30, 0x00],  # 6
    [0x01, 0x71, 0x09, 0x05, 0x03, 0x00],  # 7
    [0x36, 0x49, 0x49, 0x49, 0x36, 0x00],  # 8
    [0x06, 0x49, 0x49, 0x29, 0x1E, 0x00],  # 9
    [0x00, 0x36, 0x36, 0x00, 0x00, 0x00],  # :
    [0x00, 0x56, 0x36, 0x00, 0x00, 0x00],  # ;
    [0x08, 0x14, 0x22, 0x41, 0x00, 0x00],  # <
    [0x14, 0x14, 0x14, 0x14, 0x14, 0x00],  # =
    [0x00, 0x41, 0x22, 0x14, 0x08, 0x00],  # >
    [0x02, 0x01, 0x51, 0x09, 0x06, 0x00],  # ?
    [0x32, 0x49, 0x79, 0x41, 0x3E, 0x00],  # @
    [0x7E, 0x11, 0x11, 0x11, 0x7E, 0x00],  # A
    [0x7F, 0x49, 0x49, 0x49, 0x36, 0x00],  # B
    [0x3E, 0x41, 0x41, 0x41, 0x22, 0x00],  # C
    [0x7F, 0x41, 0x41, 0x22, 0x1C, 0x00],  # D
    [0x7F, 0x49, 0x49, 0x49, 0x41, 0x00],  # E
    [0x7F, 0x09, 0x09, 0x09, 0x01, 0x00],  # F
    [0x3E, 0x41, 0x49, 0x49, 0x7A, 0x00],  # G
    [0x7F, 0x08, 0x08, 0x08, 0x7F, 0x00],  # H
    [0x00, 0x41, 0x7F, 0x41, 0x00, 0x00],  # I
    [0x20, 0x40, 0x41, 0x3F, 0x01, 0x00],  # J
    [0x7F, 0x08, 0x14, 0x22, 0x41, 0x00],  # K
    [0x7F, 0x40, 0x40, 0x40, 0x40, 0x00],  # L
    [0x7F, 0x02, 0x0C, 0x02, 0x7F, 0x00],  # M
    [0x7F, 0x04, 0x08, 0x10, 0x7F, 0x00],  # N
    [0x3E, 0x41, 0x41, 0x41, 0x3E, 0x00],  # O
    [0x7F, 0x09, 0x09, 0x09, 0x06, 0x00],  # P
    [0x3E, 0x41, 0x51, 0x21, 0x5E, 0x00],  # Q
    [0x7F, 0x09, 0x19, 0x29, 0x46, 0x00],  # R
    [0x46, 0x49, 0x49, 0x49, 0x31, 0x00],  # S
    [0x01, 0x01, 0x7F, 0x01, 0x01, 0x00],  # T
    [0x3F, 0x40, 0x40, 0x40, 0x3F, 0x00],  # U
    [0x1F, 0x20, 0x40, 0x20, 0x1F, 0x00],  # V
    [0x3F, 0x40, 0x38, 0x40, 0x3F, 0x00],  # W
    [0x63, 0x14, 0x08, 0x14, 0x63, 0x00],  # X
    [0x07, 0x08, 0x70, 0x08, 0x07, 0x00],  # Y
    [0x61, 0x51, 0x49, 0x45, 0x43, 0x00],  # Z
    [0x00, 0x7F, 0x41, 0x41, 0x00, 0x00],  # [
    [0x02, 0x04, 0x08, 0x10, 0x20, 0x00],  # backslash
    [0x00, 0x41, 0x41, 0x7F, 0x00, 0x00],  # ]
    [0x04, 0x02, 0x01, 0x02, 0x04, 0x00],  # ^
    [0x40, 0x40, 0x40, 0x40, 0x40, 0x00],  # _
    [0x00, 0x01, 0x02, 0x04, 0x00, 0x00],  # `
    [0x20, 0x54, 0x54, 0x54, 0x78, 0x00],  # a
    [0x7F, 0x48, 0x44, 0x44, 0x38, 0x00],  # b
    [0x38, 0x44, 0x44, 0x44, 0x20, 0x00],  # c
    [0x38, 0x44, 0x44, 0x48, 0x7F, 0x00],  # d
    [0x38, 0x54, 0x54, 0x54, 0x18, 0x00],  # e
    [0x08, 0x7E, 0x09, 0x01, 0x02, 0x00],  # f
    [0x0C, 0x52, 0x52, 0x52, 0x3E, 0x00],  # g
    [0x7F, 0x08, 0x04, 0x04, 0x78, 0x00],  # h
    [0x00, 0x44, 0x7D, 0x40, 0x00, 0x00],  # i
    [0x20, 0x40, 0x44, 0x3D, 0x00, 0x00],  # j
    [0x7F, 0x10, 0x28, 0x44, 0x00, 0x00],  # k
    [0x00, 0x41, 0x7F, 0x40, 0x00, 0x00],  # l
    [0x7C, 0x04, 0x18, 0x04, 0x78, 0x00],  # m
    [0x7C, 0x08, 0x04, 0x04, 0x78, 0x00],  # n
    [0x38, 0x44, 0x44, 0x44, 0x38, 0x00],  # o
    [0x7C, 0x14, 0x14, 0x14, 0x08, 0x00],  # p
    [0x08, 0x14, 0x14, 0x18, 0x7C, 0x00],  # q
    [0x7C, 0x08, 0x04, 0x04, 0x08, 0x00],  # r
    [0x48, 0x54, 0x54, 0x54, 0x20, 0x00],  # s
    [0x04, 0x3F, 0x44, 0x40, 0x20, 0x00],  # t
    [0x3C, 0x40, 0x40, 0x20, 0x7C, 0x00],  # u
    [0x1C, 0x20, 0x40, 0x20, 0x1C, 0x00],  # v
    [0x3C, 0x40, 0x30, 0x40, 0x3C, 0x00],  # w
    [0x44, 0x28, 0x10, 0x28, 0x44, 0x00],  # x
    [0x0C, 0x50, 0x50, 0x50, 0x3C, 0x00],  # y
    [0x44, 0x64, 0x54, 0x4C, 0x44, 0x00],  # z
    [0x00, 0x08, 0x36, 0x41, 0x00, 0x00],  # {
    [0x00, 0x00, 0x7F, 0x00, 0x00, 0x00],  # |
    [0x00, 0x41, 0x36, 0x08, 0x00, 0x00],  # }
    [0x10, 0x08, 0x08, 0x10, 0x08, 0x00],  # ~
    [0x78, 0x46, 0x41, 0x46, 0x78, 0x00]   # Degrees
]

# 特殊字符索引
CHAR_DEGREE = 94  # 摄氏度符号

# ================== OLED函数 ==================
def oled_init():
    global oled_present, i2c
    commands = [
        0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40,
        0x8D, 0x14, 0x20, 0x00, 0xA1, 0xC8, 0xDA, 0x12,
        0x81, 0xCF, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6, 0xAF
    ]
    for cmd in commands:
        send_command(cmd)
        time.sleep_ms(1)
    oled_clear()

def send_command(cmd):
    if oled_present:
        i2c.writeto(OLED_ADDR, b'\x00' + bytes([cmd]))

def send_data(data):
    if not oled_present:
        return
    if isinstance(data, int):
        data = [data]
    i2c.writeto(OLED_ADDR, b'\x40' + bytes(data))

def oled_clear():
    if not oled_present:
        return
    for page in range(0, 8):
        send_command(0xB0 | page)
        send_command(0x00)
        send_command(0x10)
        for _ in range(0, 128):
            send_data(0x00)

def set_cursor(page, column):
    if not oled_present:
        return
    send_command(0xB0 | page)
    send_command(0x00 | (column & 0x0F))
    send_command(0x10 | (column >> 4))

def draw_char(col, row, char):
    if not oled_present:
        return
    ascii_val = ord(char)
    if ascii_val < 32 or ascii_val > 126:
        char_index = 0
    else:
        char_index = ascii_val - 32
    set_cursor(row, col)
    char_data = FONT_6X8[char_index]
    send_data(char_data)

def draw_string(col, row, text):
    if not oled_present:
        return
    for char in text:
        draw_char(col, row, char)
        col += 6
        if col > 122:
            col = 0
            row += 1
            if row > 7:
                row = 0

def draw_float(col, row, value, decimals=1):
    if not oled_present or value is None:
        return
    text = f"{value:.{decimals}f}"
    draw_string(col, row, text)

def draw_hline(row, col_start, col_end):
    if not oled_present:
        return
    set_cursor(row, col_start)
    data = [0xFF] * (col_end - col_start + 1)
    send_data(data)

def update_oled_display():
    global shared_data, shared_lock
    with shared_lock:
        pressure = shared_data['pressure']
        temperature = shared_data['temperature']
        frame_count = shared_data['frame_count']
        highest_priority = shared_data['highest_priority']
        highest_stain = shared_data['highest_stain']
        system_status = shared_data['system_status']

    # 显示系统标题
    draw_string(20, 0, "Stain Monitor")

    # 显示污渍状态
    #draw_string(0, 2, "Stain:")
    #stain_text = f"{highest_stain}(P{highest_priority})"
    #draw_string(36, 2, stain_text)

    # 显示温度
    draw_string(0, 3, "Temp:")
    if temperature is not None:
        draw_float(36, 3, temperature, 1)
        draw_char(72, 3, chr(176))  # 度符号
        draw_string(78, 3, "C")
    else:
        draw_string(36, 3, "N/A")

    # 显示气压
    draw_string(0, 4, "Press:")
    if pressure is not None:
        draw_float(36, 4, pressure, 1)
        draw_string(72, 4, "hPa")
    else:
        draw_string(36, 4, "N/A")

    # 显示系统状态
    #draw_string(0, 6, "Status:")
    #draw_string(42, 6, system_status)

    # 显示帧计数
    #draw_string(80, 6, f"Fr:{frame_count}")

    # 显示底部状态栏
    #draw_hline(7, 0, 127)
    #draw_string(0, 7, "K230 CANMV")

def oled_thread():
    global oled_present, i2c
    print("启动OLED线程...")

    # 初始化I2C
    try:
        fpioa = FPIOA()
        fpioa.set_function(44, FPIOA.IIC3_SCL)
        fpioa.set_function(45, FPIOA.IIC3_SDA)
        i2c = I2C(3, freq=400_000)

        # 检测OLED设备
        devices = i2c.scan()
        if OLED_ADDR in devices:
            oled_present = True
            oled_init()
            print("OLED初始化成功")
        else:
            print("未检测到OLED设备")
    except Exception as e:
        print(f"OLED初始化失败: {e}")
        oled_present = False

    # OLED主循环
    while True:
        if oled_present:
            update_oled_display()
        time.sleep(1)

# ================== BMP280函数 ==================
def bmp280_init():
    global digT1, digT2, digT3, digP1, digP2, digP3, digP4, digP5, digP6, digP7, digP8, digP9
    global bmp280_present, i2c, error_count
    error_count = 0

    try:
        # 扫描I2C设备
        devices = i2c.scan()
        if BMP280_ADDR not in devices:
            print(f"错误: 在I2C地址0x{BMP280_ADDR:02x}未找到BMP280")
            bmp280_present = False
            return False

        # 读取校准参数
        calib = i2c.readfrom_mem(BMP280_ADDR, 0x88, 24)
        digT1 = (calib[1] << 8) | calib[0]
        digT2 = (calib[3] << 8) | calib[2]
        if digT2 > 32767: digT2 -= 65536
        digT3 = (calib[5] << 8) | calib[4]
        if digT3 > 32767: digT3 -= 65536
        digP1 = (calib[7] << 8) | calib[6]
        digP2 = (calib[9] << 8) | calib[8]
        if digP2 > 32767: digP2 -= 65536
        digP3 = (calib[11] << 8) | calib[10]
        if digP3 > 32767: digP3 -= 65536
        digP4 = (calib[13] << 8) | calib[12]
        if digP4 > 32767: digP4 -= 65536
        digP5 = (calib[15] << 8) | calib[14]
        if digP5 > 32767: digP5 -= 65536
        digP6 = (calib[17] << 8) | calib[16]
        if digP6 > 32767: digP6 -= 65536
        digP7 = (calib[19] << 8) | calib[18]
        if digP7 > 32767: digP7 -= 65536
        digP8 = (calib[21] << 8) | calib[20]
        if digP8 > 32767: digP8 -= 65536
        digP9 = (calib[23] << 8) | calib[22]
        if digP9 > 32767: digP9 -= 65536

        # 设置控制寄存器
        i2c.writeto_mem(BMP280_ADDR, 0xF4, b'\x27')
        time.sleep_ms(10)

        bmp280_present = True
        return True
    except Exception as e:
        print(f"BMP280初始化失败: {e}")
        bmp280_present = False
        return False

def read_bmp280():
    global last_valid_pressure, last_valid_temperature, error_count, bmp280_present
    if not bmp280_present or i2c is None:
        return last_valid_pressure, last_valid_temperature

    try:
        data = i2c.readfrom_mem(BMP280_ADDR, 0xF7, 6)
        press_raw = (data[0] << 12) | (data[1] << 4) | (data[2] >> 4)
        temp_raw = (data[3] << 12) | (data[4] << 4) | (data[5] >> 4)

        # 温度补偿计算
        var1 = ((temp_raw) / 16384.0 - (digT1) / 1024.0) * (digT2)
        var2 = (((temp_raw) / 131072.0 - (digT1) / 8192.0) *
                ((temp_raw) / 131072.0 - (digT1) / 8192.0)) * (digT3)
        t_fine = var1 + var2
        temperature = t_fine / 5120.0

        # 气压补偿计算
        var1 = t_fine / 2.0 - 64000.0
        var2 = var1 * var1 * digP6 / 32768.0
        var2 = var2 + var1 * digP5 * 2.0
        var2 = var2 / 4.0 + digP4 * 65536.0
        var1 = (digP3 * var1 * var1 / 524288.0 + digP2 * var1) / 524288.0
        var1 = (1.0 + var1 / 32768.0) * digP1
        p = 1048576.0 - press_raw
        p = (p - (var2 / 4096.0)) * 6250.0 / var1
        var1 = digP9 * p * p / 2147483648.0
        var2 = p * digP8 / 32768.0
        pressure = p + (var1 + var2 + digP7) / 16.0
        pressure = pressure / 100.0

        # 检查数据有效性
        if pressure < 300 or pressure > 1100 or temperature < -40 or temperature > 85:
            raise ValueError("传感器读数超出有效范围")

        error_count = 0
        last_valid_pressure = pressure
        last_valid_temperature = temperature
        return pressure, temperature
    except OSError as e:
        error_count += 1
        print(f"BMP280通信错误 ({error_count}/{MAX_ERROR_COUNT}): {e}")
        if error_count >= MAX_ERROR_COUNT:
            bmp280_init()
        return last_valid_pressure, last_valid_temperature
    except Exception as e:
        error_count += 1
        print(f"BMP280数据处理异常 ({error_count}/{MAX_ERROR_COUNT}): {e}")
        return last_valid_pressure, last_valid_temperature

# ================== 污渍检测函数 ==================
def two_side_pad_param(input_size, output_size):
    ratio_w = output_size[0] / input_size[0]
    ratio_h = output_size[1] / input_size[1]
    ratio = min(ratio_w, ratio_h)
    new_w = int(ratio * input_size[0])
    new_h = int(ratio * input_size[1])
    dw = (output_size[0] - new_w) / 2
    dh = (output_size[1] - new_h) / 2
    top = int(round(dh - 0.1))
    bottom = int(round(dh + 0.1))
    left = int(round(dw - 0.1))
    right = int(round(dw - 0.1))
    return top, bottom, left, right, ratio

def read_deploy_config(config_path):
    with open(config_path, 'r') as f:
        try:
            return ujson.load(f)
        except Exception as e:
            print(f"配置文件解析错误: {e}")
            return {}

def get_priority_info(det_boxes, labels):
    priority_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    highest_priority = 5
    highest_priority_stain = "无污渍"

    for box in det_boxes:
        stain_type = labels[box[0]]
        priority = STAIN_PRIORITY.get(stain_type, 4)
        if priority < highest_priority:
            highest_priority = priority
            highest_priority_stain = stain_type
        if priority in priority_counts:
            priority_counts[priority] += 1

    return highest_priority, highest_priority_stain, priority_counts

def detection():
    global current_frame, bmp280_present, shared_data, shared_lock

    # 启动OLED线程
    _thread.start_new_thread(oled_thread, ())
    time.sleep(1)  # 等待OLED初始化

    # 初始化传感器
    bmp280_ok = bmp280_init()
    print(f"BMP280初始化状态: {'成功' if bmp280_ok else '失败'}")

    # 加载部署配置
    deploy_conf = read_deploy_config(config_path)
    if not deploy_conf:
        print("错误：无法加载部署配置，系统退出")
        return -1

    # 从配置中获取参数
    kmodel_name = deploy_conf["kmodel_path"]
    labels = deploy_conf["categories"]
    confidence_threshold = deploy_conf["confidence_threshold"]
    nms_threshold = deploy_conf["nms_threshold"]
    img_size = deploy_conf["img_size"]
    num_classes = deploy_conf["num_classes"]
    color_four = get_colors(num_classes)
    nms_option = deploy_conf["nms_option"]
    model_type = deploy_conf["model_type"]

    if model_type == "AnchorBaseDet":
        anchors = deploy_conf["anchors"][0] + deploy_conf["anchors"][1] + deploy_conf["anchors"][2]
    else:
        anchors = []

    kmodel_frame_size = img_size
    frame_size = [OUT_RGB888P_WIDTH, OUT_RGB888P_HEIGH]
    strides = [8, 16, 32]

    # 计算预处理填充参数
    top, bottom, left, right, ratio = two_side_pad_param(frame_size, kmodel_frame_size)

    # 初始化AI推理引擎
    kpu = nn.kpu()
    kpu.load_kmodel(root_path + kmodel_name)

    # 初始化AI2D预处理引擎
    ai2d = nn.ai2d()
    ai2d.set_dtype(nn.ai2d_format.NCHW_FMT, nn.ai2d_format.NCHW_FMT, np.uint8, np.uint8)
    ai2d.set_pad_param(True, [0, 0, 0, 0, top, bottom, left, right], 0, [114, 114, 114])
    ai2d.set_resize_param(True, nn.interp_method.tf_bilinear, nn.interp_mode.half_pixel)
    ai2d_builder = ai2d.build(
        [1, 3, OUT_RGB888P_HEIGH, OUT_RGB888P_WIDTH],
        [1, 3, kmodel_frame_size[1], kmodel_frame_size[0]]
    )

    # 初始化摄像头传感器
    sensor = Sensor()
    sensor.reset()
    sensor.set_hmirror(False)
    sensor.set_vflip(False)
    sensor.set_framesize(width=DISPLAY_WIDTH, height=DISPLAY_HEIGHT)
    sensor.set_pixformat(PIXEL_FORMAT_YUV_SEMIPLANAR_420)
    sensor.set_framesize(width=OUT_RGB888P_WIDTH, height=OUT_RGB888P_HEIGH, chn=CAM_CHN_ID_2)
    sensor.set_pixformat(PIXEL_FORMAT_RGB_888_PLANAR, chn=CAM_CHN_ID_2)

    # 配置显示系统
    sensor_bind_info = sensor.bind_info(x=0, y=0, chn=CAM_CHN_ID_0)
    Display.bind_layer(**sensor_bind_info, layer=Display.LAYER_VIDEO1)

    if display_mode == "lcd":
        Display.init(Display.ST7701, to_ide=True)
    else:
        Display.init(Display.LT9611, to_ide=True)

    osd_img = image.Image(DISPLAY_WIDTH, DISPLAY_HEIGHT, image.ARGB8888)

    # 初始化媒体管理器
    MediaManager.init()

    # 启动摄像头
    sensor.run()

    # 初始化AI2D输出张量
    data = np.ones((1, 3, kmodel_frame_size[1], kmodel_frame_size[0]), dtype=np.uint8)
    ai2d_output_tensor = nn.from_numpy(data)

    # ================== 主循环 ==================
    print("进入主循环...")
    while True:
        current_frame += 1

        with ScopedTiming("total", debug_mode > 0):
            # 按指定频率读取BMP280数据
            if bmp280_present and current_frame % bmp280_read_interval == 0:
                pressure, temperature = read_bmp280()
                with shared_lock:
                    shared_data['pressure'] = pressure
                    shared_data['temperature'] = temperature

            # 捕获图像
            rgb888p_img = sensor.snapshot(chn=CAM_CHN_ID_2)

            if rgb888p_img.format() == image.RGBP888:
                ai2d_input = rgb888p_img.to_numpy_ref()
                ai2d_input_tensor = nn.from_numpy(ai2d_input)

                # 执行AI2D预处理
                ai2d_builder.run(ai2d_input_tensor, ai2d_output_tensor)

                # 模型推理
                kpu.set_input_tensor(0, ai2d_output_tensor)
                kpu.run()

                # 获取输出结果
                results = []
                for i in range(kpu.outputs_size()):
                    out_data = kpu.get_output_tensor(i)
                    result = out_data.to_numpy().flatten()
                    del out_data
                    results.append(result)

                # 后处理
                det_boxes = aicube.anchorbasedet_post_process(
                    results[0], results[1], results[2],
                    kmodel_frame_size, frame_size, strides,
                    num_classes, confidence_threshold,
                    nms_threshold, anchors, nms_option
                )

                # 污渍优先级评估
                highest_priority = 5
                highest_stain = "无污渍"
                priority_counts = {1: 0, 2: 0, 3: 0, 4: 0}

                if det_boxes:
                    highest_priority, highest_stain, priority_counts = get_priority_info(det_boxes, labels)

                # 更新共享数据
                with shared_lock:
                    shared_data['highest_priority'] = highest_priority
                    shared_data['highest_stain'] = highest_stain
                    shared_data['frame_count'] = current_frame
                    shared_data['system_status'] = "运行中"

                # 绘制UI
                osd_img.clear()

                # ========== 顶部状态栏绘制 ==========
                status_bar_height = 60
                osd_img.draw_rectangle(0, 0, DISPLAY_WIDTH, status_bar_height,
                                      color=(0, 0, 0, 180), fill=True)

                priority_color = PRIORITY_COLORS.get(highest_priority, (255, 255, 255))
                priority_text = f"清洁优先级: {highest_stain} (等级{highest_priority})"
                osd_img.draw_string_advanced(10, 10, 32, priority_text, color=priority_color)

                if highest_stain != "无污渍":
                    advice = CLEANING_ADVICE.get(highest_stain, "建议清理")
                    advice_text = f"建议: {advice}"
                    osd_img.draw_string_advanced(10, 40, 24, advice_text, color=(255, 255, 255))

                # ========== 污渍统计面板 ==========
                stats_x = DISPLAY_WIDTH - 150
                stats_y = 10
                osd_img.draw_string_advanced(stats_x, stats_y, 24, "污渍统计:", color=(200, 200, 200))
                stats_y += 30

                for prio in sorted(priority_counts.keys()):
                    count = priority_counts[prio]
                    if count > 0:
                        color = PRIORITY_COLORS.get(prio, (255, 255, 255))
                        stain_name = [k for k, v in STAIN_PRIORITY.items() if v == prio][0]
                        stat_text = f"P{prio}: {stain_name}x{count}"
                        osd_img.draw_string_advanced(stats_x, stats_y, 24, stat_text, color=color)
                        stats_y += 30

                # ========== 传感器状态面板 ==========
                sensor_x = DISPLAY_WIDTH - 200
                sensor_y = DISPLAY_HEIGHT - 90
                osd_img.draw_rectangle(sensor_x, sensor_y, 190, 80,
                                      color=(0, 0, 0, 150), fill=True)

                # 显示温度
                if shared_data['temperature'] is not None:
                    temp_text = f"温度: {shared_data['temperature']:.1f}°C"
                    osd_img.draw_string_advanced(sensor_x + 10, sensor_y + 25, 20, temp_text, color=(0, 200, 255))
                else:
                    osd_img.draw_string_advanced(sensor_x + 10, sensor_y + 25, 20, "温度: --", color=(200, 200, 200))

                # 显示气压
                if shared_data['pressure'] is not None:
                    press_text = f"气压: {shared_data['pressure']:.1f} hPa"
                    osd_img.draw_string_advanced(sensor_x + 10, sensor_y + 45, 20, press_text, color=(0, 200, 255))
                else:
                    osd_img.draw_string_advanced(sensor_x + 10, sensor_y + 45, 20, "气压: --", color=(200, 200, 200))

                # ========== 绘制检测框和标签 ==========
                if det_boxes:
                    for box in det_boxes:
                        x1, y1, x2, y2 = box[2], box[3], box[4], box[5]
                        stain_type = labels[box[0]]
                        confidence = box[1]
                        priority = STAIN_PRIORITY.get(stain_type, 4)
                        color = PRIORITY_COLORS.get(priority, (255, 255, 255))

                        x = int(x1 * DISPLAY_WIDTH / OUT_RGB888P_WIDTH)
                        y = int(y1 * DISPLAY_HEIGHT / OUT_RGB888P_HEIGH) + status_bar_height
                        w = int((x2 - x1) * DISPLAY_WIDTH / OUT_RGB888P_WIDTH)
                        h = int((y2 - y1) * DISPLAY_HEIGHT / OUT_RGB888P_HEIGH)

                        osd_img.draw_rectangle(x, y, w, h, color=color, thickness=3)
                        label_text = f"{stain_type} {confidence:.2f}"
                        osd_img.draw_string_advanced(x, y - 30, 28, label_text, color=color)

                # 显示结果到OSD层
                Display.show_image(osd_img, 0, 0, Display.LAYER_OSD3)

                # ========== 控制台输出 ==========
                print("\n" + "=" * 50)
                print(f"检测到污渍数量: {len(det_boxes)}")
                if det_boxes:
                    print(f"最高优先级污渍: {highest_stain} (等级{highest_priority})")
                    print("污渍分布统计:")
                    for prio in sorted(priority_counts.keys()):
                        count = priority_counts[prio]
                        if count > 0:
                            stain_name = [k for k, v in STAIN_PRIORITY.items() if v == prio][0]
                            print(f"  等级{prio}: {stain_name} - {count}个")
                    print(f"清洁建议: {CLEANING_ADVICE.get(highest_stain, '常规清理')}")
                else:
                    print("未检测到污渍，区域清洁")

                # 定期内存回收
                if current_frame % 100 == 0:
                    gc.collect()

            rgb888p_img = None

    # 清理资源
    print("系统正在关闭...")
    sensor.stop()
    Display.deinit()
    MediaManager.deinit()
    del ai2d_output_tensor
    gc.collect()
    time.sleep(1)
    nn.shrink_memory_pool()
    print("系统已关闭")
    return 0

if __name__ == "__main__":
    try:
        detection()
    except Exception as e:
        print(f"主程序错误: {e}")
        with shared_lock:
            shared_data['system_status'] = "错误"
