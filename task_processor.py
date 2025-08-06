#!/usr/bin/env python3

import threading
import queue
import time
import math
from datetime import datetime
from typing import List, Optional, Dict, Tuple
from robot_manager import Task, TaskType, TaskStatus, Priority, RobotState
from pinky_interfaces.msg import Confirmation

class IntelligentTaskScheduler:
    def __init__(self, robot_manager, input_only: bool = False):
        self.robot_manager = robot_manager
        self.input_only = input_only
        self.task_completion_history = []
        
    def calculate_distance(self, pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
        return math.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
    
    def estimate_task_duration(self, robot, task: Task) -> float:
        if not robot.current_pose or task.destination not in self.robot_manager.location_manager.all_locations:
            return 300.0
        current_pos = (robot.current_pose.position.x, robot.current_pose.position.y)
        dest_pos = self.robot_manager.location_manager.get_location_coordinates(task.destination)
        if task.type == TaskType.DELIVERY:
            pickup_pos = self.robot_manager.location_manager.get_location_coordinates("픽업대")
            pickup_distance = self.calculate_distance(current_pos, pickup_pos)
            delivery_distance = self.calculate_distance(pickup_pos, dest_pos)
            total_distance = pickup_distance + delivery_distance
            travel_time = total_distance / robot.average_speed
            handling_time = 30.0
            queue_length = self.robot_manager.location_manager.get_queue_length('픽업대')
            queue_wait_time = queue_length * 60.0
            return travel_time + handling_time + queue_wait_time
        else:
            distance = self.calculate_distance(current_pos, dest_pos)
            return distance / robot.average_speed
    
    def calculate_robot_availability_time(self, robot) -> float:
        current_time = time.time()
        if robot.state == RobotState.IDLE:
            return current_time
        elif robot.current_task:
            remaining_time = self.estimate_task_duration(robot, robot.current_task)
            return current_time + remaining_time
        else:
            return current_time + 60.0
    
    def calculate_priority_score(self, task: Task) -> float:
        base_score = task.priority.value * 100
        current_time = time.time()
        age_minutes = (current_time - task.created_time) / 60.0
        urgency_bonus = age_minutes * 2
        deadline_penalty = 0
        if task.deadline:
            time_until_deadline = (task.deadline - current_time) / 60.0
            if time_until_deadline < 30:
                deadline_penalty = 100
            elif time_until_deadline < 60:
                deadline_penalty = 50
        return base_score + urgency_bonus + deadline_penalty
    
    def find_optimal_robot(self, task: Task, log_message: callable) -> Optional[str]:
        # input_only 모드에서도 로봇 찾기 활성화!
        log_message(f"🧠 AI 분석 중: {task.destination}에 {task.item if task.item else '이동'} 작업", is_command=True)
        if task.type == TaskType.DELIVERY:
            queue_length = self.robot_manager.location_manager.get_queue_length('픽업대')
            is_busy = self.robot_manager.location_manager.is_location_busy('픽업대')
            occupant = self.robot_manager.location_manager.location_occupancy.get('픽업대', '없음')
            log_message(f"📦 픽업대 현황: {'사용중' if is_busy else '비어있음'} (사용자: {occupant}), 대기: {queue_length}명", is_command=True)
        
        candidates = []
        for robot_name, robot in self.robot_manager.robots.items():
            if robot.state == RobotState.LOW_BATTERY:
                log_message(f"❌ {robot_name}: 배터리 부족 ({robot.battery_level:.1f}%)", is_command=True)
                continue
            if not robot.current_pose:
                current_time = time.time()
                time_since_last_pose = current_time - robot.last_pose_time
                log_message(f"❌ {robot_name}: 위치 정보 없음 (마지막 업데이트: {time_since_last_pose:.1f}초 전)", is_command=True)
                continue
            
            available_time = self.calculate_robot_availability_time(robot)
            current_time = time.time()
            wait_time = max(0, available_time - current_time)
            task_duration = self.estimate_task_duration(robot, task)
            total_completion_time = wait_time + task_duration
            current_pos = (robot.current_pose.position.x, robot.current_pose.position.y)
            if task.destination in self.robot_manager.location_manager.all_locations:
                dest_pos = self.robot_manager.location_manager.get_location_coordinates(task.destination)
                distance = self.calculate_distance(current_pos, dest_pos)
                distance_score = max(0, 100 - distance * 50)
            else:
                distance_score = 0
            efficiency_score = robot.efficiency_score * 50
            battery_score = (robot.battery_level - 40) * 2
            wait_penalty = wait_time * 2
            queue_penalty = 0
            if task.type == TaskType.DELIVERY:
                queue_length = self.robot_manager.location_manager.get_queue_length('픽업대')
                queue_penalty = queue_length * 20
            total_score = distance_score + efficiency_score + battery_score - wait_penalty - queue_penalty
            candidates.append({
                'robot_name': robot_name,
                'total_score': total_score,
                'distance': distance if 'distance' in locals() else 999,
                'wait_time': wait_time,
                'completion_time': total_completion_time,
                'battery': robot.battery_level,
                'efficiency': robot.efficiency_score,
                'state': robot.state.value,
                'queue_penalty': queue_penalty
            })
            log_message(f"🤖 {robot_name}: 점수 {total_score:.1f} (거리:{distance:.2f}m, 대기:{wait_time:.0f}s, 배터리:{robot.battery_level:.1f}%, 큐페널티:{queue_penalty})", is_command=True)
        
        if not candidates:
            log_message("❌ 사용 가능한 로봇이 없습니다!", is_command=True)
            return None
        best_robot = max(candidates, key=lambda x: x['total_score'])
        log_message(f"🎯 최적 선택: {best_robot['robot_name']} (점수: {best_robot['total_score']:.1f})", is_command=True)
        log_message(f"└─ 예상 완료 시간: {best_robot['completion_time']:.1f}초 후", is_command=True)
        return best_robot['robot_name']
    
    def update_robot_efficiency(self, robot_name: str, task: Task, actual_duration: float, log_message: callable):
        robot = self.robot_manager.robots[robot_name]
        estimated_duration = task.estimated_duration
        if estimated_duration > 0:
            accuracy = min(estimated_duration / actual_duration, 2.0)
            alpha = 0.3
            robot.efficiency_score = (1 - alpha) * robot.efficiency_score + alpha * accuracy
            log_message(f"📊 {robot_name} 효율성 업데이트: {robot.efficiency_score:.2f}", is_command=True)

class ROSATaskProcessor:
    """작업 처리 및 AI 스케줄링"""
    
    def __init__(self, robot_manager):
        self.robot_manager = robot_manager
        self.scheduler = IntelligentTaskScheduler(robot_manager)
        
        # 작업 큐
        self.global_task_queue: List[Task] = []
        self.suspended_tasks: List[Task] = []
        self.completed_tasks: List[Task] = []
        
        # 명령 처리
        self.command_queue = queue.Queue()
        
        # 확인 처리
        self.waiting_for_global_confirmation = False
        self.global_confirmation_prompt = ""
        self.confirmation_robot = ""
        
        # 모드 설정
        self.status_only = False
        self.input_only = False
        self.gui = None
        
        # 타이머 설정
        self.robot_manager.create_timer(0.1, self.process_commands)
        self.robot_manager.create_timer(1.0, self.task_processor)
        self.robot_manager.create_timer(10.0, self.optimize_task_queue)
        
        self.log_message("📋 ROSA 작업 처리기 시작!", is_command=False)
    
    def set_gui(self, gui):
        """GUI 참조 설정"""
        self.gui = gui
    
    def log_message(self, message: str, level: str = "INFO", is_command: bool = False):
        """로그 메시지 출력 (명령 결과인지 시스템 로그인지 구분)"""
        log_type = "COMMAND" if is_command else "SYSTEM"
        
        if self.status_only:
            if is_command:
                # 명령 결과는 터미널에 출력
                print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
            elif self.gui:
                # 시스템 로그는 GUI에 출력
                self.gui.add_log(message, level)
        elif self.input_only:
            # input-only 모드: 모든 로그를 status 창으로 전송
            self.robot_manager.publish_log_message(message, level, log_type)
        else:
            # 통합 모드: 로컬 터미널에 출력
            print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    
    def command_log(self, message: str, level: str = "INFO"):
        """명령 결과 로그 (터미널 출력용)"""
        self.log_message(message, level, is_command=True)
    
    def system_log(self, message: str, level: str = "INFO"):
        """시스템 로그 (GUI 출력용)"""
        self.log_message(message, level, is_command=False)
    
    def start_input_thread(self):
        """입력 스레드 시작"""
        def input_thread():
            if self.input_only:
                print("💡 ROSA 명령 입력 모드")
                print("=" * 50)
                print("📋 사용 가능한 명령어:")
                print("  • '면회실 가' - AI가 최적 로봇 선택")
                print("  • '왼쪽방에 물 배달해줘' - 배달 작업")
                print("  • '3번 로봇 충전소 가' - 특정 로봇 지정")
                print("  • 'status' - 현재 상태 확인")
                print("  • 'queue' - 작업 대기열 확인")
                print("  • 'clear' - 모든 대기 작업 취소")
                print("  • 'quit' - 종료")
                print("=" * 50)
                
                while True:
                    try:
                        cmd = input(f"🤖 [ROSA] 명령 > ").strip()
                        if cmd:
                            self.command_queue.put(cmd)
                    except (EOFError, KeyboardInterrupt):
                        print("👋 종료")
                        break
                    except Exception as e:
                        print(f"⚠️ 입력 오류: {e}")
            else:
                # 통합 모드
                print("\n💡 명령어:")
                print("  '면회실 가' - AI가 최적 로봇 선택")
                print("  '3번 로봇 충전소 가' - 특정 로봇 지정")
                print("  'debug' - 상세 디버그 정보")
                print("  'status' - 현재 상태")
                print("=" * 50)
                
                while True:
                    try:
                        cmd = input(f"🤖 [ROSA] 명령 > ").strip()
                        
                        if cmd:
                            self.command_queue.put(cmd)
                    except (EOFError, KeyboardInterrupt):
                        self.log_message("👋 종료")
                        break
                    except Exception as e:
                        print(f"⚠️ 입력 오류: {e}")
        
        threading.Thread(target=input_thread, daemon=True).start()
    
    def process_commands(self):
        """명령 처리"""
        if self.status_only:
            return
            
        while not self.command_queue.empty():
            cmd = self.command_queue.get().strip()
            
            if not cmd:
                continue
            
            if cmd.lower() in ['quit', 'exit', '종료']:
                self.log_message("👋 시스템 종료", is_command=True)
                import rclpy
                rclpy.shutdown()
                return
            
            if cmd.lower() == 'debug':
                self.show_debug_info()
                continue
            elif cmd.lower() == 'status':
                self.show_status()
                continue
            elif cmd.lower() == 'queue':
                self.show_queue()
                continue
            elif cmd.lower() == 'clear':
                self.clear_all_tasks()
                continue
            
            # 확인 요청은 GUI에서만 처리하도록 변경
            # if self.waiting_for_global_confirmation:
            #     self.handle_confirmation(cmd)
            #     continue
            
            self.parse_intelligent_command(cmd)
    
    def parse_intelligent_command(self, cmd: str):
        """AI 기반 자연어 명령 처리"""
        if self.status_only:
            return
        
        self.log_message(f"🧠 AI 명령 분석: '{cmd}'", is_command=True)
        
        # 우선순위 감지
        priority = Priority.NORMAL
        if any(word in cmd.lower() for word in ['급', '빨리', 'urgent', '긴급']):
            priority = Priority.HIGH
            self.log_message("⚡ 높은 우선순위로 설정", is_command=True)
        elif any(word in cmd.lower() for word in ['천천히', '나중에', 'low']):
            priority = Priority.LOW
            self.log_message("🐌 낮은 우선순위로 설정", is_command=True)
        
        # 로봇 지정 감지
        robot_name = None
        for i, rname in enumerate(['3번', '8번', '9번']):
            if rname in cmd:
                robot_name = self.robot_manager.robot_names[i]
                cmd = cmd.replace(rname, '').strip()
                self.log_message(f"🎯 수동 로봇 지정: {robot_name}", is_command=True)
                break
        
        # 목적지 감지
        destination = None
        for location in self.robot_manager.location_manager.main_locations.keys():
            if location in cmd:
                destination = location
                break
        
        if not destination and "충전소" in cmd:
            if not robot_name:
                self.log_message("❌ '충전소' 명령은 로봇을 지정해야 합니다. (예: '3번 로봇 충전소 가')", "ERROR", is_command=True)
                return
            destination = self.robot_manager.get_charge_station_for_robot(robot_name)
            self.log_message(f"ℹ️ '{destination}'로 이동 명령으로 해석", is_command=True)
        
        if not destination:
            self.log_message("❌ 목적지를 찾을 수 없습니다.", "ERROR", is_command=True)
            self.log_message(f"💡 사용 가능한 위치: {', '.join(self.robot_manager.location_manager.main_locations.keys())}", is_command=True)
            return
        
        # 작업 유형 및 물품 감지
        task_type = TaskType.SIMPLE_MOVE
        item = ""
        
        if any(word in cmd for word in ['배달', '갖다', '전달', '운반', '가져가']):
            task_type = TaskType.DELIVERY
            self.log_message("📦 배송 작업으로 분류", is_command=True)
            
            if "물" in cmd:
                item = "물"
            elif "서류" in cmd:
                item = "서류"
            elif "상자" in cmd:
                item = "상자"
            elif "음식" in cmd:
                item = "음식"
            else:
                item = "물품"
        else:
            self.log_message("🚶 이동 작업으로 분류", is_command=True)
        
        # 작업 생성
        task_id = f"AI{len(self.global_task_queue) + len(self.suspended_tasks) + len(self.completed_tasks) + 1:03d}"
        task = Task(
            id=task_id,
            type=task_type,
            destination=destination,
            item=item,
            priority=priority,
            created_time=time.time()
        )
        
        # 로봇 할당 (사용 가능한 로봇이 없어도 작업 생성)
        if robot_name is None:
            robot_name = self.scheduler.find_optimal_robot(task, self.log_message)
            if robot_name is None:
                self.log_message("⏳ 현재 사용 가능한 로봇이 없습니다. 대기열에 추가합니다.", "WARNING", is_command=True)
                # 로봇이 없어도 작업을 생성하고 대기열에 추가
                task.robot_name = ""  # 로봇 미할당 상태
                task.estimated_duration = 300.0  # 기본값
            else:
                task.robot_name = robot_name
                task.estimated_duration = self.scheduler.estimate_task_duration(
                    self.robot_manager.robots[robot_name], task
                )
        else:
            # 특정 로봇 지정된 경우
            robot = self.robot_manager.robots[robot_name]
            if robot.state == RobotState.LOW_BATTERY:
                self.log_message(f"❌ {robot_name} 배터리 부족으로 업무 불가", "ERROR", is_command=True)
                return
            if robot.current_task:
                self.log_message(f"❌ {robot_name}이 다른 업무 진행 중", "ERROR", is_command=True)
                return
            if not robot.current_pose:
                self.log_message(f"❌ {robot_name} 위치 정보가 없습니다.", "ERROR", is_command=True)
                return
            
            task.robot_name = robot_name
            task.estimated_duration = self.scheduler.estimate_task_duration(robot, task)
        
        self.global_task_queue.append(task)
        
        # 성공 메시지
        self.log_message("✅ 작업 생성 완료!", "SUCCESS", is_command=True)
        self.log_message(f"🆔 작업 ID: {task_id}", is_command=True)
        
        if task.robot_name:
            self.log_message(f"🤖 할당 로봇: {task.robot_name}", is_command=True)
            self.log_message("🚀 작업 실행 시작!", is_command=True)
        else:
            self.log_message(f"🤖 할당 로봇: 대기 중 (로봇 연결 시 자동 할당)", is_command=True)
            self.log_message("⏳ 대기열에서 로봇 연결 대기 중...", is_command=True)
            
        self.log_message(f"📍 목적지: {destination}", is_command=True)
        if item:
            self.log_message(f"📦 물품: {item}", is_command=True)
        self.log_message(f"⚡ 우선순위: {priority.name}", is_command=True)
        self.log_message(f"⏱️ 예상 소요 시간: {task.estimated_duration:.1f}초", is_command=True)
    
    def task_processor(self):
        """작업 처리 메인 루프"""
        for robot_name, robot in self.robot_manager.robots.items():
            if robot.state == RobotState.LOW_BATTERY:
                if robot.current_task:
                    self.system_log(f"⚠️ {robot_name} 배터리 부족으로 작업 중단", "WARNING")
                    self.suspend_robot_task(robot_name)
                continue
            
            if not robot.current_task:
                self.assign_next_task(robot_name)
            
            if robot.current_task:
                self.process_robot_task(robot_name)
        
        self.process_location_queues()
    
    def suspend_robot_task(self, robot_name: str):
        """로봇 작업 중단"""
        robot = self.robot_manager.robots[robot_name]
        if robot.current_task:
            robot.current_task.status = TaskStatus.PENDING
            robot.current_task.robot_name = ""
            self.suspended_tasks.append(robot.current_task)
            robot.current_task = None
            robot.task_step = 0
            self.robot_manager.location_manager.leave_queue('픽업대', robot_name)
            robot.queue_position = -1
    
    def process_location_queues(self):
        """위치별 대기줄 처리"""
        if not self.robot_manager.location_manager.is_location_busy('픽업대'):
            next_robot = self.robot_manager.location_manager.get_next_in_queue('픽업대')
            if next_robot:
                robot = self.robot_manager.robots[next_robot]
                if robot.current_task and robot.current_task.type == TaskType.DELIVERY and robot.task_step == 0.5:
                    self.system_log(f"📢 {next_robot} 픽업대 차례입니다! 이동하세요.")
                    robot.task_step = 1
                    robot.state = RobotState.WORKING
                    robot.queue_position = -1
    
    def assign_next_task(self, robot_name: str):
        """로봇에 다음 작업 할당"""
        robot = self.robot_manager.robots[robot_name]
        
        # 1단계: 이미 할당된 작업 찾기
        for i, task in enumerate(self.global_task_queue):
            if task.robot_name == robot_name:
                robot.current_task = self.global_task_queue.pop(i)
                robot.current_task.status = TaskStatus.IN_PROGRESS
                robot.state = RobotState.WORKING
                
                self.command_log(f"🎯 {robot_name} 기존 할당 업무 시작!")
                self._start_task_execution(robot_name, robot.current_task)
                return
        
        # 2단계: 미할당 작업 중에서 최적 작업 찾기 (로봇이 새로 연결되었을 때)
        if not robot.current_pose:
            return  # 위치 정보가 없으면 할당하지 않음
            
        unassigned_tasks = [(i, task) for i, task in enumerate(self.global_task_queue) if not task.robot_name]
        if unassigned_tasks:
            # 우선순위가 가장 높은 작업 선택
            unassigned_tasks.sort(key=lambda x: self.scheduler.calculate_priority_score(x[1]), reverse=True)
            
            task_index, best_task = unassigned_tasks[0]
            best_task.robot_name = robot_name
            best_task.estimated_duration = self.scheduler.estimate_task_duration(robot, best_task)
            
            robot.current_task = self.global_task_queue.pop(task_index) 
            robot.current_task.status = TaskStatus.IN_PROGRESS
            robot.state = RobotState.WORKING
            
            self.command_log(f"🎯 {robot_name} 대기열에서 새 업무 자동 할당!")
            self.command_log(f"📋 작업 ID: {robot.current_task.id}")
            self._start_task_execution(robot_name, robot.current_task)
    
    def _start_task_execution(self, robot_name: str, task):
        """작업 실행 시작"""
        robot = self.robot_manager.robots[robot_name]
        
        if task.type == TaskType.DELIVERY:
            self.command_log(f"📦 {robot_name} → {task.destination}에 {task.item} 배달 시작")
            
            if self.robot_manager.location_manager.is_location_busy('픽업대'):
                queue_pos = self.robot_manager.location_manager.join_queue('픽업대', robot_name)
                robot.queue_position = queue_pos
                robot.task_step = 0.5
                robot.state = RobotState.WAITING_IN_QUEUE
                self.command_log(f"📶 픽업대 사용 중! {robot_name} 대기줄 {queue_pos + 1}번째")
                
                wait_pos = self.robot_manager.location_manager.get_waiting_position_for_queue('픽업대', queue_pos)
                if wait_pos:
                    self.robot_manager.move_robot_to_coordinates(robot_name, wait_pos, f"픽업대기장소 {queue_pos + 1}번째")
            else:
                robot.task_step = 1
                self.command_log(f"📦 픽업대 비어있음 - 바로 이동")
        else:
            self.command_log(f"🚶 {robot_name} → {task.destination} 이동 시작")
            robot.task_step = 1
    
    def process_robot_task(self, robot_name: str):
        """로봇 작업 처리"""
        robot = self.robot_manager.robots[robot_name]
        task = robot.current_task
        
        if robot.waiting_for_confirmation or self.waiting_for_global_confirmation:
            return
        
        if task.type == TaskType.SIMPLE_MOVE:
            if not robot.is_moving and robot.last_goal_time == 0:
                self.system_log(f"🚶 {robot_name} {task.destination}로 이동 시작")
                self.robot_manager.move_robot_to_location(robot_name, task.destination)
            elif self.robot_manager.robot_has_arrived_at(robot_name, task.destination):
                self.command_log(f"📍 {robot_name} {task.destination} 도착 - 대기/복귀 선택 대기")
                self.ask_robot_stay_or_return(robot_name)
            return
        
        if robot.task_step == 0.5:
            return
            
        elif robot.task_step == 1:
            if not robot.is_moving and robot.last_goal_time == 0:
                self.system_log(f"📦 {robot_name} 픽업대로 이동 시작")
                self.robot_manager.move_robot_to_location(robot_name, "픽업대")
            elif self.robot_manager.robot_has_arrived_at(robot_name, "픽업대"):
                self.robot_manager.location_manager.occupy_location('픽업대', robot_name)
                robot.task_step = 1.5
                self.command_log(f"📦 {robot_name} 픽업대 도착 - {task.item} 적재 대기")
                self.waiting_for_global_confirmation = True
                self.global_confirmation_prompt = "item_loaded"
                self.confirmation_robot = robot_name
                
                # ROS 메시지로 확인 요청 전송 (GUI가 있든 없든 항상 전송)
                self.send_confirmation_request(robot_name, "item_loaded")
        
        elif robot.task_step == 2:
            if not robot.is_moving and robot.last_goal_time == 0:
                self.system_log(f"🚚 {robot_name} {task.destination}로 배달 시작")
                self.robot_manager.move_robot_to_location(robot_name, task.destination)
            elif self.robot_manager.robot_has_arrived_at(robot_name, task.destination):
                robot.task_step = 2.5
                self.command_log(f"📍 {robot_name} {task.destination} 도착 - {task.item} 전달 대기")
                self.waiting_for_global_confirmation = True
                self.global_confirmation_prompt = "item_delivered"
                self.confirmation_robot = robot_name
                
                # ROS 메시지로 확인 요청 전송 (GUI가 있든 없든 항상 전송)
                self.send_confirmation_request(robot_name, "item_delivered")
    
    def send_confirmation_request(self, robot_name: str, prompt: str):
        """확인 요청 ROS 메시지 전송"""
        msg = Confirmation()
        msg.robot_name = robot_name
        msg.prompt = prompt
        msg.confirmed = False  # 요청임을 나타냄
        self.robot_manager.confirmation_pub.publish(msg)
        print(f"[DEBUG] 확인 요청 ROS 메시지 전송: {robot_name}, {prompt}")
    
    def ask_robot_stay_or_return(self, robot_name: str):
        """로봇 이동 완료 후 대기 여부 확인"""
        robot = self.robot_manager.robots[robot_name]
        self.command_log(f"📍 {robot_name} {robot.current_task.destination} 도착 - 대기/복귀 선택 대기")
        self.waiting_for_global_confirmation = True
        self.global_confirmation_prompt = "stay_or_return"
        self.confirmation_robot = robot_name
        
        # ROS 메시지로 확인 요청 전송 (GUI가 있든 없든 항상 전송)
        self.send_confirmation_request(robot_name, "stay_or_return")
    
    def handle_confirmation_from_ros(self, msg: Confirmation):
        """ROS에서 온 확인 응답 처리"""
        if msg.robot_name == self.confirmation_robot and msg.prompt == self.global_confirmation_prompt:
            self.system_log(f"📨 GUI에서 확인 응답 수신: {msg.robot_name} - {'YES' if msg.confirmed else 'NO'}")
            self.handle_confirmation('yes' if msg.confirmed else 'no')
    
    def handle_confirmation(self, response: str):
        """사용자 확인 처리"""
        response = response.lower().strip()
        robot_name = self.confirmation_robot
        robot = self.robot_manager.robots[robot_name]
        
        if response in ['yes', 'y', 'ㅇ', '네', '예']:
            if self.global_confirmation_prompt == "item_loaded":
                self.command_log(f"✅ {robot_name} 물품 적재 확인 - 배달 시작")
                robot.task_step = 2
                self.robot_manager.location_manager.release_location('픽업대', robot_name)
                self.clear_confirmation()
                
            elif self.global_confirmation_prompt == "item_delivered":
                self.command_log(f"✅ {robot_name} 배달 완료 확인")
                self.clear_confirmation()
                self.complete_robot_task(robot_name)
                
            elif self.global_confirmation_prompt == "stay_or_return":
                self.command_log(f"✅ {robot_name} 현재 위치에서 대기")
                self.complete_robot_task_without_return(robot_name)
                self.clear_confirmation()
                
        else:
            if self.global_confirmation_prompt == "stay_or_return":
                self.command_log(f"🏠 {robot_name} 충전소로 복귀")
                self.complete_robot_task(robot_name)
                self.clear_confirmation()
            else:
                self.command_log(f"❌ {robot_name} 확인 거부 - 재시도 대기", "WARNING")
    
    def clear_confirmation(self):
        """확인 상태 초기화"""
        self.waiting_for_global_confirmation = False
        self.global_confirmation_prompt = ""
        self.confirmation_robot = ""
    
    def complete_robot_task(self, robot_name: str):
        """로봇 작업 완료 (충전소 복귀)"""
        robot = self.robot_manager.robots[robot_name]
        if robot.current_task:
            actual_duration = time.time() - robot.current_task.created_time
            self.scheduler.update_robot_efficiency(robot_name, robot.current_task, actual_duration, self.log_message)
            
            robot.current_task.status = TaskStatus.COMPLETED
            self.completed_tasks.append(robot.current_task)
            self.command_log(f"✅ {robot_name} 업무 완료: {robot.current_task.id}", "SUCCESS")
            self.command_log(f"📊 소요 시간: {actual_duration:.1f}초 (예상: {robot.current_task.estimated_duration:.1f}초)")
            
            has_next_task = any(task.robot_name == robot_name for task in self.global_task_queue)
            if has_next_task:
                self.command_log(f"🔄 {robot_name} 다음 업무가 있어 계속 진행")
            else:
                charge_station = self.robot_manager.get_charge_station_for_robot(robot_name)
                self.command_log(f"🏠 {robot_name} 충전소({charge_station})로 복귀")
                self.robot_manager.move_robot_to_location(robot_name, charge_station)
            
            robot.current_task = None
            robot.task_step = 0
            robot.queue_position = -1
            robot.state = RobotState.IDLE
    
    def complete_robot_task_without_return(self, robot_name: str):
        """로봇 작업 완료 (충전소 복귀 없이 대기)"""
        robot = self.robot_manager.robots[robot_name]
        if robot.current_task:
            actual_duration = time.time() - robot.current_task.created_time
            self.scheduler.update_robot_efficiency(robot_name, robot.current_task, actual_duration, self.log_message)
            
            robot.current_task.status = TaskStatus.COMPLETED
            self.completed_tasks.append(robot.current_task)
            self.command_log(f"✅ {robot_name} 업무 완료: {robot.current_task.id}", "SUCCESS")
            self.command_log(f"📊 소요 시간: {actual_duration:.1f}초 (예상: {robot.current_task.estimated_duration:.1f}초)")
            self.command_log(f"⏸️ {robot_name} 현재 위치에서 대기 중...")
            
            robot.current_task = None
            robot.task_step = 0
            robot.queue_position = -1
            robot.state = RobotState.IDLE
    
    def optimize_task_queue(self):
        """작업 대기열 최적화"""
        if len(self.global_task_queue) <= 1:
            return
        
        self.system_log("🔧 작업 대기열 최적화 중...")
        
        self.global_task_queue.sort(
            key=lambda task: self.scheduler.calculate_priority_score(task),
            reverse=True
        )
        
        self.system_log("✅ 우선순위 기반 재정렬 완료")
        
        if self.suspended_tasks:
            self.system_log(f"🔄 중단된 작업 {len(self.suspended_tasks)}개 재할당 중...")
            
            for suspended_task in self.suspended_tasks[:]:
                optimal_robot = self.scheduler.find_optimal_robot(suspended_task, self.log_message)
                if optimal_robot:
                    suspended_task.robot_name = optimal_robot
                    self.global_task_queue.insert(0, suspended_task)
                    self.suspended_tasks.remove(suspended_task)
                    self.system_log(f"↻ {suspended_task.id} → {optimal_robot}")
    
    def clear_all_tasks(self):
        """모든 대기 작업 취소"""
        if self.status_only:
            return
        
        cleared_count = len(self.global_task_queue)
        suspended_count = len(self.suspended_tasks)
        
        self.global_task_queue.clear()
        self.suspended_tasks.clear()
        
        for location_name in self.robot_manager.location_manager.location_queues.keys():
            self.robot_manager.location_manager.location_queues[location_name].clear()
            self.robot_manager.location_manager.location_occupancy[location_name] = None
        
        for robot in self.robot_manager.robots.values():
            robot.queue_position = -1
            if robot.state == RobotState.WAITING_IN_QUEUE:
                robot.state = RobotState.IDLE
        
        total_cleared = cleared_count + suspended_count
        self.command_log(f"🗑️ {total_cleared}개 작업이 취소되었습니다. (대기: {cleared_count}, 중단: {suspended_count})", "SUCCESS")
        self.command_log("🚶‍♂️ 모든 대기줄이 초기화되었습니다.")
    
    def show_status(self):
        """현재 상태 표시"""
        if self.status_only:
            return
            
        self.command_log("\n📊 지능형 ROSA 상태")
        self.command_log("=" * 60)
        
        # 로봇 상태
        self.command_log("🤖 로봇 상태:")
        for robot_name, robot in self.robot_manager.robots.items():
            status_icon = "🟢" if robot.state == RobotState.IDLE else "🔵" if robot.state == RobotState.MOVING else "🟡"
            battery_icon = "🔋" if robot.battery_level > 60 else "🪫"
            
            self.command_log(f"  {status_icon} {robot_name}:")
            self.command_log(f"     {battery_icon} 배터리: {robot.battery_level:.1f}%")
            self.command_log(f"     📍 위치: {self.robot_manager.get_current_location_name(robot_name)}")
            self.command_log(f"     🤖 상태: {robot.state.value}")
            
            if robot.current_task:
                if robot.current_task.type == TaskType.DELIVERY:
                    self.command_log(f"     📦 현재 업무: {robot.current_task.destination}에 {robot.current_task.item} 배달")
                else:
                    self.command_log(f"     🚶 현재 업무: {robot.current_task.destination}로 이동")
                self.command_log(f"     📊 진행 상황: {self.robot_manager.get_detailed_progress_description(robot)}")
        
        # 대기열 요약
        self.command_log(f"\n📝 작업 현황:")
        self.command_log(f"  🔄 대기 중: {len(self.global_task_queue)}개")
        self.command_log(f"  ⏸️ 중단됨: {len(self.suspended_tasks)}개")
        self.command_log(f"  ✅ 완료됨: {len(self.completed_tasks)}개")
    
    def show_queue(self):
        """작업 대기열 표시"""
        if self.status_only:
            return
            
        self.command_log("\n📝 작업 대기열")
        self.command_log("=" * 60)
        
        if not self.global_task_queue:
            self.command_log("현재 대기 중인 작업이 없습니다.")
        else:
            self.command_log("우선순위 순서:")
            for i, task in enumerate(self.global_task_queue, 1):
                priority_icons = {"LOW": "🔵", "NORMAL": "🟡", "HIGH": "🔴", "URGENT": "⚡"}
                icon = priority_icons.get(task.priority.name, "⚪")
                
                if task.type == TaskType.DELIVERY:
                    self.command_log(f"  {i}. {icon} {task.id} ({task.robot_name}): {task.destination}에 {task.item} 배달")
                else:
                    self.command_log(f"  {i}. {icon} {task.id} ({task.robot_name}): {task.destination}로 이동")
                self.command_log(f"     ⏱️ 예상 소요: {task.estimated_duration:.1f}초")
        
        # 진행 중인 작업
        active_tasks = []
        for robot_name, robot in self.robot_manager.robots.items():
            if robot.current_task:
                active_tasks.append(f"{robot.current_task.id} ({robot_name})")
        
        if active_tasks:
            self.command_log(f"\n🚀 진행 중인 작업: {', '.join(active_tasks)}")
    
    def show_debug_info(self):
        """디버그 정보 표시"""
        if self.status_only:
            return
            
        self.command_log("\n🔍 상세 디버그 정보")
        self.command_log("=" * 60)
        
        current_time = time.time()
        
        for robot_name, robot in self.robot_manager.robots.items():
            self.command_log(f"\n🤖 {robot_name} 상세 정보:")
            self.command_log(f"   📍 위치 데이터: {'✅' if robot.current_pose else '❌'}")
            
            if robot.current_pose:
                x = robot.current_pose.position.x
                y = robot.current_pose.position.y
                self.command_log(f"   📊 좌표: ({x:.4f}, {y:.4f})")
                self.command_log(f"   📏 위치 업데이트: {current_time - robot.last_pose_time:.1f}초 전")
            else:
                self.command_log(f"   ⚠️ 위치 데이터 없음")
            
            self.command_log(f"   🔋 배터리: {robot.battery_level:.1f}%")
            self.command_log(f"   🚶 움직임: {'✅' if robot.is_moving else '❌'}")
            self.command_log(f"   📋 현재 작업: {robot.current_task.id if robot.current_task else '없음'}")
            self.command_log(f"   🤖 상태: {robot.state.value}")
            self.command_log(f"   📈 효율성: {robot.efficiency_score:.2f}")
            
            if robot.queue_position >= 0:
                self.command_log(f"   🚶‍♂️ 대기순서: {robot.queue_position + 1}번째")