"""常驻协调进程（简化骨架，不能直接运行）。

两件事：每 30 秒补满工人位置；有事件时叫醒一轮「协调员」会话，由它核收、补队列、排审查。
"""
import time

TARGET_WORKERS = 12          # 默认目标，实际以内存和可独立推进的任务数为准
HEAVY_MAX = 2                # 吃内存的重任务同时最多 2 个
MIN_GAP = 15 * 60            # 两次协调轮至少隔 15 分钟
HEARTBEAT = 3 * 3600         # 距上一轮满 3 小时也跑一轮兜底（重启后从记录里取上一轮时间）
ACK_TIMEOUT = 180            # 协调员 3 分钟不确认接手，通道锁住

WAKE_EVENTS = (
    "worker_returned",         # 工人交卷
    "host_compute_finished",   # 主机计算结束
    "registered_wait_met",     # 上一轮登记要等的文件出现了，或约定时刻到了
    "rulings_or_decisions_changed",  # 待裁决事项或现行决定改了
    "unpaused",                # 维护者解除暂停
    "quota_restored",          # 额度恢复
)


def may_launch(board, quota, slots) -> bool:
    return not board.paused() and quota.dispatch_allowed() and slots.free() > 0


def loop(queue, workers, events, coordinator, board, quota, slots):
    last_coord = coordinator.last_finished_at()
    while True:
        # 1) 补满工人：先查暂停、额度和全局位置；只取获准范围内的任务
        while (workers.running() < TARGET_WORKERS and queue.has_ready()
               and may_launch(board, quota, slots)):
            task = queue.next(allow_heavy=workers.heavy() < HEAVY_MAX)
            if task is None or not task.within_authorized_scope():
                break
            workers.launch(task, model=task.role_model())  # 执行和审查分属不同厂商

        # 2) 按事件叫醒协调轮；通道锁住时什么都不起，等人处理
        now = time.time()
        due = events.any(WAKE_EVENTS) or now - last_coord >= HEARTBEAT
        if (due and not coordinator.blocked() and not coordinator.running()
                and now - last_coord >= MIN_GAP):
            if not coordinator.start(ack_timeout=ACK_TIMEOUT):
                coordinator.block("no ack")   # 人来解锁，或交给另一家模型接手
            last_coord = now
        time.sleep(30)
