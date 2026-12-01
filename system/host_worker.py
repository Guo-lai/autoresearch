"""主机侧计算工人（简化骨架，不能直接运行；轮询间隔和回执字段仅作示意）。

云端连不进主机：主机上的工人主动去看板的任务队列领活，算完交回执。
工人只执行主机本地允许的计算入口，队列里写什么都不能越过这一层。
主机关机或离线时，队列里的任务只是等着，云端不重派。
"""
import time

POLL_SECONDS = 60
LOCAL_ALLOWED_ENTRYPOINTS = {"eeg_compute"}   # 本地配置，云端改不了


def work_forever(board, runner, worker_id="gpu-01"):
    while True:
        task = board.claim_next(worker_id)          # 带版本号的领取，两台工人不会抢到同一单
        if task is None:
            time.sleep(POLL_SECONDS)
            continue
        if task.entrypoint not in LOCAL_ALLOWED_ENTRYPOINTS:
            board.submit_receipt(task.id, {"refused": "entrypoint not allowed on this host"})
            continue
        result = runner.run(
            task.entrypoint,
            inputs=task.inputs,                     # 输入按内容哈希固定
            memory_limit=task.memory_limit,
            timeout=task.timeout,
        )
        board.submit_receipt(task.id, {
            "exit_code": result.exit_code,
            "peak_memory": result.peak_memory,
            "artifacts": result.artifact_hashes,    # 只回传摘要和哈希，原始数据留在主机
            "started": result.started,
            "finished": result.finished,
        })
