#!/usr/bin/env python3

import tkinter as tk
from tkinter import ttk, scrolledtext
from tkinter import font as tkFont
from datetime import datetime
from robot_manager import RobotState, TaskType
from pinky_interfaces.msg import Confirmation

class StatusDisplayGUI:
    """향상된 상태 표시 GUI"""
    
    def __init__(self, robot_manager, task_processor):
        self.robot_manager = robot_manager
        self.task_processor = task_processor
        self.root = tk.Tk()
        self.root.title("🤖 ROSA 로봇 관제 시스템 - 상태 모니터")
        self.root.geometry("1500x900")
        self.root.configure(bg='#2b2b2b')
        
        # 폰트 설정
        self.font_large = tkFont.Font(family="맑은 고딕", size=12, weight="bold")
        self.font_medium = tkFont.Font(family="맑은 고딕", size=10)
        self.font_small = tkFont.Font(family="맑은 고딕", size=9)
        
        self.setup_widgets()
        self.confirmation_active = False
        self.current_confirmation = None
        
    def setup_widgets(self):
        # 메인 프레임
        main_frame = tk.Frame(self.root, bg='#2b2b2b')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 상단: 제목 및 시간
        header_frame = tk.Frame(main_frame, bg='#2b2b2b')
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        title_label = tk.Label(header_frame, text="🤖 ROSA 로봇 관제 시스템 - 상태 모니터", 
                              font=self.font_large, fg='#00ff88', bg='#2b2b2b')
        title_label.pack(side=tk.LEFT)
        
        self.time_label = tk.Label(header_frame, text="", 
                                  font=self.font_medium, fg='#ffffff', bg='#2b2b2b')
        self.time_label.pack(side=tk.RIGHT)
        
        # 좌측: 로봇 상태
        left_frame = tk.Frame(main_frame, bg='#2b2b2b')
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        robot_label = tk.Label(left_frame, text="🤖 로봇 상태", 
                              font=self.font_large, fg='#ffaa00', bg='#2b2b2b')
        robot_label.pack(anchor='w')
        
        # 로봇 상태 트리뷰
        robot_frame = tk.Frame(left_frame, bg='#3b3b3b', relief=tk.RAISED, bd=1)
        robot_frame.pack(fill=tk.X, pady=(5, 10))
        
        robot_columns = ('로봇', '상태', '배터리', '진행상황', '현재위치')
        self.robot_tree = ttk.Treeview(robot_frame, columns=robot_columns, show='headings', height=4)
        
        # 컬럼 설정
        self.robot_tree.heading('로봇', text='로봇')
        self.robot_tree.heading('상태', text='상태')
        self.robot_tree.heading('배터리', text='배터리')
        self.robot_tree.heading('진행상황', text='진행상황')
        self.robot_tree.heading('현재위치', text='현재위치')
        
        self.robot_tree.column('로봇', width=80, anchor='center')
        self.robot_tree.column('상태', width=100, anchor='center')
        self.robot_tree.column('배터리', width=90, anchor='center')
        self.robot_tree.column('진행상황', width=280, anchor='center')
        self.robot_tree.column('현재위치', width=120, anchor='center')
        
        # 스크롤바
        robot_scrollbar = ttk.Scrollbar(robot_frame, orient=tk.VERTICAL, command=self.robot_tree.yview)
        self.robot_tree.configure(yscrollcommand=robot_scrollbar.set)
        
        self.robot_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        robot_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 작업 대기열
        queue_label = tk.Label(left_frame, text="📝 작업 대기열", 
                              font=self.font_large, fg='#ffaa00', bg='#2b2b2b')
        queue_label.pack(anchor='w', pady=(10, 0))
        
        queue_frame = tk.Frame(left_frame, bg='#3b3b3b', relief=tk.RAISED, bd=1)
        queue_frame.pack(fill=tk.X, pady=(5, 10))
        
        queue_columns = ('우선순위', '작업ID', '로봇', '목적지', '물품', '예상시간')
        self.queue_tree = ttk.Treeview(queue_frame, columns=queue_columns, show='headings', height=4)
        
        for col in queue_columns:
            self.queue_tree.heading(col, text=col)
            self.queue_tree.column(col, width=100, anchor='center')
        
        queue_scrollbar = ttk.Scrollbar(queue_frame, orient=tk.VERTICAL, command=self.queue_tree.yview)
        self.queue_tree.configure(yscrollcommand=queue_scrollbar.set)
        
        self.queue_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        queue_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 확인 요청 프레임 (작업대기열 바로 아래) - 항상 표시하되 내용만 변경
        self.confirmation_frame = tk.Frame(left_frame, bg='#ff6600', relief=tk.RAISED, bd=3)
        self.confirmation_frame.pack(fill=tk.X, pady=(5, 0))  # 항상 표시
        
        conf_title = tk.Label(self.confirmation_frame, text="❓ 확인 요청", 
                             font=self.font_large, fg='#ffffff', bg='#ff6600')
        conf_title.pack(pady=(10, 5))
        
        self.confirmation_text = tk.Label(self.confirmation_frame, text="확인 요청이 없습니다.", 
                                         font=self.font_medium, fg='#ffffff', bg='#ff6600',
                                         wraplength=700)
        self.confirmation_text.pack(pady=5)
        
        button_frame = tk.Frame(self.confirmation_frame, bg='#ff6600')
        button_frame.pack(pady=(10, 15))
        
        self.yes_button = tk.Button(button_frame, text="✅ YES", 
                                   font=self.font_medium, bg='#00aa00', fg='white',
                                   command=self.on_yes_click, width=12, height=2, state='disabled')
        self.yes_button.pack(side=tk.LEFT, padx=20)
        
        self.no_button = tk.Button(button_frame, text="❌ NO", 
                                  font=self.font_medium, bg='#aa0000', fg='white',
                                  command=self.on_no_click, width=12, height=2, state='disabled')
        self.no_button.pack(side=tk.LEFT, padx=20)
        
        # 우측: 시스템 로그
        right_frame = tk.Frame(main_frame, bg='#2b2b2b')
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        log_label = tk.Label(right_frame, text="📄 시스템 로그", 
                            font=self.font_large, fg='#ffaa00', bg='#2b2b2b')
        log_label.pack(anchor='w')
        
        log_frame = tk.Frame(right_frame, bg='#3b3b3b', relief=tk.RAISED, bd=1)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, 
                                                 bg='#1e1e1e', fg='#00ff00',
                                                 font=self.font_small,
                                                 wrap=tk.WORD, height=25)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
    def add_log(self, message: str, level: str = "INFO"):
        """로그 메시지 추가"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # 색상 설정
        colors = {
            "INFO": "#00ff00",
            "WARNING": "#ffaa00", 
            "ERROR": "#ff0000",
            "SUCCESS": "#00ffaa"
        }
        color = colors.get(level, "#ffffff")
        
        # 로그 추가
        formatted_msg = f"[{timestamp}] {message}\n"
        
        self.log_text.insert(tk.END, formatted_msg)
        self.log_text.see(tk.END)
        
        # 최대 라인 수 제한 (성능 향상)
        lines = self.log_text.get("1.0", tk.END).split('\n')
        if len(lines) > 1000:
            # 처음 500줄 삭제
            self.log_text.delete("1.0", "500.0")
    
    def update_display(self):
        """화면 업데이트"""
        # 시간 업데이트
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.time_label.config(text=current_time)
        
        # 로봇 상태 업데이트
        self.update_robot_status()
        
        # 작업 대기열 업데이트
        self.update_queue_status()
        
        # 200ms 후 다시 업데이트
        self.root.after(200, self.update_display)
    
    def update_robot_status(self):
        """로봇 상태 트리뷰 업데이트"""
        # 기존 항목 삭제
        for item in self.robot_tree.get_children():
            self.robot_tree.delete(item)
        
        # 로봇 상태 추가
        for robot_name, robot in self.robot_manager.robots.items():
            # 상태 결정 (연결되지 않은 로봇도 고려)
            if robot.current_pose is None:
                state_text = "연결안됨"
            elif robot.current_task:
                if robot.current_task.type == TaskType.DELIVERY:
                    if robot.task_step == 0.5:
                        state_text = "대기중"
                    elif robot.task_step <= 1.5:
                        state_text = "픽업중"
                    else:
                        state_text = "배달중"
                else:
                    state_text = "이동중"
            elif robot.state == RobotState.LOW_BATTERY:
                state_text = "배터리부족"
            elif robot.state == RobotState.CHARGING:
                state_text = "충전중"
            elif robot.state == RobotState.MOVING:
                state_text = "복귀중"
            else:
                state_text = "대기중"
            
            # 배터리 표시 (연결되지 않은 로봇은 "알 수 없음")
            if robot.current_pose is None:
                battery_text = "알 수 없음"
            else:
                battery_icon = "🔋" if robot.battery_level > 60 else "🪫" if robot.battery_level > 20 else "🚨"
                battery_text = f"{battery_icon} {robot.battery_level:.1f}%"
            
            # 진행상황 결정 (더 구체적으로)
            if robot.current_pose is None:
                progress = "연결되지 않음"
            elif robot.current_task:
                task = robot.current_task
                if task.type == TaskType.DELIVERY:
                    if robot.task_step == 0.5:
                        if robot.queue_position >= 0:
                            progress = f"픽업대 대기줄 {robot.queue_position + 1}번째"
                        else:
                            progress = "픽업대 대기 중"
                    elif robot.task_step == 1:
                        progress = "픽업대로 이동 중"
                    elif robot.task_step == 1.5:
                        progress = f"픽업대에서 {task.item} 적재 대기"
                    elif robot.task_step == 2:
                        progress = f"{task.destination}로 {task.item} 배달 중"
                    elif robot.task_step == 2.5:
                        progress = f"{task.destination}에서 {task.item} 전달 완료 대기"
                    else:
                        progress = f"{task.destination}로 {task.item} 배달 중"
                else:
                    progress = f"{task.destination}로 이동 중"
            elif robot.state == RobotState.LOW_BATTERY:
                progress = "배터리 부족 - 작업 불가"
            elif robot.state == RobotState.MOVING:
                charge_station = self.robot_manager.get_charge_station_for_robot(robot_name)
                progress = f"{charge_station}로 복귀 중"
            elif robot.state == RobotState.CHARGING:
                progress = "충전 중"
            else:
                progress = "대기 중"
            
            # 위치
            location = self.robot_manager.get_current_location_name(robot_name)
            
            # 연결 상태에 따른 색상 태그
            if robot.current_pose is None:
                tag = "disconnected"
            elif robot.battery_level < 40:
                tag = "low_battery"
            elif robot.current_task:
                tag = "working"
            else:
                tag = "normal"
            
            # 행 추가
            item_id = self.robot_tree.insert('', 'end', values=(
                robot_name, state_text, battery_text, progress, location
            ), tags=(tag,))
        
        # 태그 색상 설정
        self.robot_tree.tag_configure("disconnected", foreground="gray")
        self.robot_tree.tag_configure("low_battery", foreground="red")
        self.robot_tree.tag_configure("working", foreground="blue")
        self.robot_tree.tag_configure("normal", foreground="black")
    
    def update_queue_status(self):
        """작업 대기열 트리뷰 업데이트"""
        # 기존 항목 삭제
        for item in self.queue_tree.get_children():
            self.queue_tree.delete(item)
        
        # task_processor가 없으면 업데이트 불가
        if not self.task_processor or not hasattr(self.task_processor, 'global_task_queue'):
            return
        
        
        # 진행 중인 작업 먼저 추가
        for robot_name, robot in self.robot_manager.robots.items():
            if robot.current_task:
                task = robot.current_task
                priority_icons = {
                    "LOW": "🔵",
                    "NORMAL": "🟡", 
                    "HIGH": "🔴",
                    "URGENT": "⚡"
                }
                
                priority_text = f"{priority_icons.get(task.priority.name, '⚪')} {task.priority.name}"
                item_text = task.item if task.item else "-"
                estimated_time = f"{task.estimated_duration:.0f}초"
                
                # 진행 중임을 표시
                self.queue_tree.insert('', 'end', values=(
                    f"🚀 {priority_text}", f"[진행중] {task.id}", robot_name, 
                    task.destination, item_text, estimated_time
                ), tags=("working",))
        
        # 대기 중인 작업 추가
        queue_count = len(self.task_processor.global_task_queue)
        for i, task in enumerate(self.task_processor.global_task_queue, 1):
            priority_icons = {
                "LOW": "🔵",
                "NORMAL": "🟡", 
                "HIGH": "🔴",
                "URGENT": "⚡"
            }
            
            priority_text = f"{priority_icons.get(task.priority.name, '⚪')} {task.priority.name}"
            item_text = task.item if task.item else "-"
            estimated_time = f"{task.estimated_duration:.0f}초"
            
            robot_text = task.robot_name if task.robot_name else "미할당"
            
            self.queue_tree.insert('', 'end', values=(
                f"⏳ {priority_text}", f"[대기{i}] {task.id}", robot_text, 
                task.destination, item_text, estimated_time
            ), tags=("waiting" if task.robot_name else "unassigned",))
        
        # 태그 색상 설정
        self.queue_tree.tag_configure("working", foreground="blue", background="lightblue")
        self.queue_tree.tag_configure("waiting", foreground="black")
        self.queue_tree.tag_configure("unassigned", foreground="red", background="lightyellow")
    
    def show_confirmation_request(self, robot_name: str, prompt: str):
        """확인 요청 표시"""
        print(f"[DEBUG] show_confirmation_request 호출: {robot_name}, {prompt}")
        
        prompt_texts = {
            "item_loaded": f"❓ {robot_name} 로봇에 물품이 적재되었나요?",
            "item_delivered": f"❓ {robot_name} 로봇이 물품을 전달했나요?",
            "stay_or_return": f"❓ {robot_name} 로봇이 현재 위치에서 대기할까요?\n(YES: 현재 위치 대기, NO: 충전소 복귀)"
        }
        
        display_text = prompt_texts.get(prompt, f"❓ {robot_name}: {prompt}")
        
        # 텍스트 업데이트
        self.confirmation_text.config(text=display_text)
        
        # 현재 확인 요청 정보 저장
        self.current_confirmation = {
            'robot_name': robot_name,
            'prompt': prompt
        }
        self.confirmation_active = True
        
        # 버튼 활성화
        self.yes_button.config(state='normal')
        self.no_button.config(state='normal')
        
        # 로그에도 메시지 추가
        self.add_log(display_text, "WARNING")
        
        # 창을 맨 앞으로 가져오기
        self.root.lift()
        self.root.attributes('-topmost', True)
        self.root.after(100, lambda: self.root.attributes('-topmost', False))
        
        # 화면 업데이트 강제
        self.root.update_idletasks()
        print(f"[DEBUG] 확인 요청 표시 완료")
    
    def on_yes_click(self):
        """YES 버튼 클릭"""
        self.send_confirmation_response(True)
        
    def on_no_click(self):
        """NO 버튼 클릭"""
        self.send_confirmation_response(False)
    
    def send_confirmation_response(self, confirmed: bool):
        """확인 응답 전송"""
        if not self.confirmation_active or not self.current_confirmation:
            return
        
        robot_name = self.current_confirmation['robot_name']
        prompt = self.current_confirmation['prompt']
        
        # ROS 메시지 전송
        msg = Confirmation()
        msg.robot_name = robot_name
        msg.prompt = prompt
        msg.confirmed = confirmed
        self.robot_manager.confirmation_pub.publish(msg)
        
        # 응답 로그 추가
        response_text = "YES" if confirmed else "NO"
        self.add_log(f"✅ 확인 응답: {robot_name} - {response_text}", "SUCCESS")
        
        # 확인 상태 초기화 (프레임은 숨기지 않고 텍스트만 변경)
        self.confirmation_text.config(text="확인 요청이 없습니다.")
        self.confirmation_active = False
        self.current_confirmation = None
        
        # 버튼 비활성화
        self.yes_button.config(state='disabled')
        self.no_button.config(state='disabled')
        
        # task_processor의 확인 상태도 초기화
        if self.task_processor:
            self.task_processor.waiting_for_global_confirmation = False
            self.task_processor.global_confirmation_prompt = ""
            self.task_processor.confirmation_robot = ""
    
    def run(self):
        """GUI 실행"""
        self.update_display()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
    
    def on_closing(self):
        """창 닫기 처리"""
        self.root.quit()
        self.root.destroy()