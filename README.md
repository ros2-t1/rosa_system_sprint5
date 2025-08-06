# 🤖 ROSA (Robot Operation & Scheduling Assistant) 다중 로봇 관제 시스템

## 1. 시스템 개요

ROSA는 3대의 로봇(DP_03, DP_08, DP_09)을 효율적으로 제어하고 작업을 할당하기 위한 중앙 관제 시스템입니다. ROS 2를 기반으로 하며, 다음과 같은 핵심 기능을 제공합니다.

- **다중 로봇 동시 제어**: 3대의 로봇을 단일 시스템에서 모니터링하고 제어합니다.
- **지능형 작업 스케줄링**: AI 기반 스케줄러가 로봇의 현재 상태(위치, 배터리, 작업 현황)를 분석하여 최적의 로봇에게 작업을 할당합니다.
- **자연어 명령 인터페이스**: "왼쪽방에 물 배달해줘"와 같은 일상적인 언어로 로봇에게 명령을 내릴 수 있습니다.
- **실시간 GUI 모니터링**: `Tkinter`로 제작된 GUI를 통해 모든 로봇의 상태, 작업 대기열, 시스템 로그를 실시간으로 확인할 수 있습니다.
- **분리된 실행 모드**: 명령을 입력하는 터미널(`--input-only`)과 상태를 확인하는 GUI(`--status-only`)를 분리하여 운영 편의성을 극대화했습니다.
- **중앙 집중식 TF 관리**: 각 로봇의 TF(Transform) 데이터를 중앙에서 집계하여 RViz 등에서 전체 로봇의 위치를 한 번에 시각화할 수 있습니다.

---

## 2. 시스템 아키텍처 및 요구사항

- **네트워크 설정**
  - **관제 PC**: `ROS_DOMAIN_ID=20`
  - **로봇 DP_03**: `ROS_DOMAIN_ID=13`
  - **로봇 DP_08**: `ROS_DOMAIN_ID=18`
  - **로봇 DP_09**: `ROS_DOMAIN_ID=19`

- **필요 ROS 2 패키지**
  - `nav2_map_server`, `domain_bridge`, `rf2o_laser_odometry`, `pinky_bringup`, `pinky_navigation`, `rviz2`

---

## 3. 시스템 실행 절차

시스템을 올바르게 실행하려면 **관제 PC**와 **각 로봇 PC**에서 아래 순서대로 명령을 실행해야 합니다.

### Ⅰ. 관제 PC 설정 (Domain ID: 20)

**총 3개의 터미널**을 열고 아래 명령어를 각각 실행합니다.

#### 터미널 1: Map 서버 실행

```bash
# 관제 PC의 도메인 ID 설정
export ROS_DOMAIN_ID=20

# Map 서버를 백그라운드에서 실행합니다.
# 맵 파일 경로는 시스템에 맞게 확인해야 합니다.
ros2 run nav2_map_server map_server --ros-args -p yaml_filename:=/home/addinedu/map_1753257471.yaml &
```

#### 터미널 2: Domain Bridge 실행

```bash
# 관제 PC의 도메인 ID 설정
export ROS_DOMAIN_ID=20

# Domain Bridge를 백그라운드에서 실행하여 로봇들과의 통신을 연결합니다.
ros2 run domain_bridge domain_bridge ~/jeong/multi_robot_project/config/0801_domain.yaml &
```

#### 터미널 3: TF Aggregator 실행

```bash
# 관제 PC의 도메인 ID 설정
export ROS_DOMAIN_ID=20

# 각 로봇의 TF 데이터를 통합하는 TF 중계기를 실행합니다.
# 이 스크립트가 있는 디렉토리에서 실행해야 합니다.
cd ~/jeong/multi_robot_project/config/
python3 0731_tf_aggregator.py
```

---

### Ⅱ. 각 로봇 PC 설정 (DP_03, DP_08, DP_09)

**3대의 로봇 각각에서** 아래의 절차를 수행합니다. 로봇별로 **3개의 터미널**이 필요합니다.

#### 로봇 1: DP_03 (Domain ID: 13)

```bash
# --- 터미널 1: RF2O Odometry 실행 ---
export ROS_DOMAIN_ID=13
ros2 launch rf2o_laser_odometry 0731_rf2o.launch.py robot_name:=DP_03

# --- 터미널 2: 로봇 Bringup 실행 ---
export ROS_DOMAIN_ID=13
# Note: 패키지를 찾지 못하는 경우, 아래와 같이 절대 경로로 실행해야 합니다.
ros2 launch ~/pinky_violet/install/pinky_bringup/share/pinky_bringup/launch/0731_bringup.launch.xml robot_name:=DP_03

# --- 터미널 3: Nav2 실행 ---
export ROS_DOMAIN_ID=13
ros2 launch pinky_navigation 0731_nav2.launch.xml namespace:=DP_03
```

#### 로봇 2: DP_08 (Domain ID: 18)

```bash
# --- 터미널 1: RF2O Odometry 실행 ---
export ROS_DOMAIN_ID=18
ros2 launch rf2o_laser_odometry 0731_rf2o.launch.py robot_name:=DP_08

# --- 터미널 2: 로봇 Bringup 실행 ---
export ROS_DOMAIN_ID=18
ros2 launch ~/pinky_violet/install/pinky_bringup/share/pinky_bringup/launch/0731_bringup.launch.xml robot_name:=DP_08

# --- 터미널 3: Nav2 실행 ---
export ROS_DOMAIN_ID=18
ros2 launch pinky_navigation 0731_nav2.launch.xml namespace:=DP_08
```

#### 로봇 3: DP_09 (Domain ID: 19)

```bash
# --- 터미널 1: RF2O Odometry 실행 ---
export ROS_DOMAIN_ID=19
ros2 launch rf2o_laser_odometry 0731_rf2o.launch.py robot_name:=DP_09

# --- 터미널 2: 로봇 Bringup 실행 ---
export ROS_DOMAIN_ID=19
ros2 launch ~/pinky_violet/install/pinky_bringup/share/pinky_bringup/launch/0731_bringup.launch.xml robot_name:=DP_09

# --- 터미널 3: Nav2 실행 ---
export ROS_DOMAIN_ID=19
ros2 launch pinky_navigation 0731_nav2.launch.xml namespace:=DP_09
```

---

### Ⅲ. 관제 프로그램 실행 (관제 PC)

모든 로봇의 실행이 완료된 후, 관제 PC에서 **추가로 3개의 터미널**을 열어 아래 프로그램들을 실행합니다.

#### 터미널 4: RViz2 시각화 실행

```bash
# 관제 PC의 도메인 ID 설정
export ROS_DOMAIN_ID=20

# RViz를 실행하여 로봇 상태를 시각적으로 모니터링합니다.
# (미리 설정된 rviz 설정 파일을 -d 옵션으로 불러오는 것을 권장합니다)
rviz2
```

#### 터미널 5: 상태/확인 GUI 실행 (`--status-only`)

```bash
# 관제 PC의 도메인 ID 설정
export ROS_DOMAIN_ID=20

# GUI를 실행합니다.
python3 ~/jeong/multi_robot_project/rosa_system_c/main.py --status-only
```

#### 터미널 6: 명령 입력 터미널 실행 (`--input-only`)

```bash
# 관제 PC의 도메인 ID 설정
export ROS_DOMAIN_ID=20

# 자연어 명령을 입력할 터미널을 실행합니다.
python3 ~/jeong/multi_robot_project/rosa_system_c/main.py --input-only
```

---

## 4. 사용법

모든 실행이 완료되면 **관제 PC의 터미널 6 (`--input-only`)** 에서 다음과 같은 자연어 명령을 내릴 수 있습니다.

- **단순 이동 (AI 로봇 선택)**: `오른쪽방 가`
- **단순 이동 (로봇 지정)**: `3번 로봇 왼쪽방 가`
- **배달 (AI 로봇 선택)**: `면회실에 물 배달해줘`
- **배달 (로봇 지정)**: `8번 로봇이 출입구로 서류 배달`
- **충전소 이동**: `9번 로봇 충전소 가`
- **복귀 (업무 할당 가능 상태로 대기)**: `3번 로봇 복귀해`

명령이 내려지면 시스템은 최적의 로봇을 판단하여 작업을 할당하고, **터미널 5 (`--status-only`)** 의 GUI와 **터미널 4 (RViz2)** 에 모든 진행 상황이 실시간으로 표시됩니다.
