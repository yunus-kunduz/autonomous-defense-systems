/* SPDX-License-Identifier: MIT */
#include <stdio.h>
#include <string.h>

#include "mkr_hal.h"
#include "mkr_scheduler.h"
#include "mkr_watchdog.h"
#include "test_runner.h"
#include "test_support.h"

typedef struct {
    uint32_t runs;
    uint64_t burn_us;
} dummy_ctx_t;

static void dummy_task(void *context)
{
    dummy_ctx_t *ctx = (dummy_ctx_t *)context;
    ctx->runs += 1u;
    if (ctx->burn_us > 0u) {
        hal_advance_us(ctx->burn_us);
    }
}

static mkr_task_t make_task(const char *name, uint32_t rate_hz, uint32_t budget_us,
                            mkr_task_fn_t fn, void *context)
{
    mkr_task_t task;
    (void)memset(&task, 0, sizeof(task));
    task.name = name;
    task.rate_hz = rate_hz;
    task.period_us = 1000000u / rate_hz;
    task.budget_us = budget_us;
    task.fn = fn;
    task.context = context;
    task.safety_relevant = true;
    return task;
}

void test_scheduler_basic(void)
{
    mkr_scheduler_t sched;
    mkr_task_t tasks[2];
    dummy_ctx_t fast = {0u, 0u};
    dummy_ctx_t slow = {0u, 0u};

    hal_init();
    hal_advance_us(1000u);
    tasks[0] = make_task("fast", 200u, 500u, dummy_task, &fast);
    tasks[1] = make_task("slow", 50u, 800u, dummy_task, &slow);
    CHECK_EQ_INT(sched_init(&sched, tasks, 2u, 1000u), MKR_OK);
    CHECK(sched_all_deadlines_met(&sched));
    CHECK_EQ_INT(sched_run_cycle(&sched, 1000u), MKR_OK);
    CHECK_EQ_INT(fast.runs, 1);
    CHECK_EQ_INT(slow.runs, 1);
    CHECK_EQ_INT(sched_cycle_count(&sched), 1);
    CHECK_EQ_INT(tasks[0].run_count, 1);
    CHECK_EQ_INT(tasks[0].next_run_us, 6000);
    CHECK_EQ_INT(tasks[1].next_run_us, 21000);

    CHECK_EQ_INT(sched_run_cycle(&sched, 6000u), MKR_OK);
    CHECK_EQ_INT(fast.runs, 2);
    CHECK_EQ_INT(slow.runs, 1);

    CHECK_EQ_INT(sched_run_cycle(&sched, 11000u), MKR_OK);
    CHECK_EQ_INT(fast.runs, 3);
    CHECK_EQ_INT(slow.runs, 1);

    CHECK_EQ_INT(sched_run_cycle(&sched, 16000u), MKR_OK);
    CHECK_EQ_INT(fast.runs, 4);
    CHECK_EQ_INT(slow.runs, 1);

    CHECK_EQ_INT(sched_run_cycle(&sched, 21000u), MKR_OK);
    CHECK_EQ_INT(fast.runs, 5);
    CHECK_EQ_INT(slow.runs, 2);
    CHECK(sched_all_deadlines_met(&sched));
    CHECK_EQ_INT(sched.deadline_miss_count, 0);

    CHECK_EQ_INT(sched_init(&sched, tasks, 0u, 0u), MKR_ERR_INVALID);
    CHECK_EQ_INT(sched_init(NULL, tasks, 2u, 0u), MKR_ERR_INVALID);
    tasks[0].budget_us = 5000u;
    CHECK_EQ_INT(sched_init(&sched, tasks, 2u, 0u), MKR_ERR_INVALID);
    tasks[0] = make_task("bad", 200u, 0u, dummy_task, &fast);
    CHECK_EQ_INT(sched_init(&sched, tasks, 2u, 0u), MKR_ERR_INVALID);
    tasks[0] = make_task("badfn", 200u, 100u, NULL, &fast);
    CHECK_EQ_INT(sched_init(&sched, tasks, 2u, 0u), MKR_ERR_INVALID);
    CHECK_EQ_INT(sched_run_cycle(NULL, 0u), MKR_ERR_INVALID);
    CHECK(sched_all_deadlines_met(NULL) == false);
    CHECK_EQ_INT(sched_cycle_count(NULL), 0);
}

void test_scheduler_deadline_budget(void)
{
    mkr_scheduler_t sched;
    mkr_task_t tasks[1];
    dummy_ctx_t ctx = {0u, 0u};

    hal_init();
    hal_advance_us(1000u);
    tasks[0] = make_task("fast", 200u, 500u, dummy_task, &ctx);
    CHECK_EQ_INT(sched_init(&sched, tasks, 1u, 1000u), MKR_OK);
    CHECK_EQ_INT(sched_run_cycle(&sched, 6001u), MKR_ERR_TIMEOUT);
    CHECK_EQ_INT(tasks[0].deadline_miss_count, 1);
    CHECK_EQ_INT(sched.deadline_miss_count, 1);
    CHECK(!sched_all_deadlines_met(&sched));
    CHECK_EQ_INT(tasks[0].next_run_us, 11000);

    ctx.burn_us = 600u;
    tasks[0] = make_task("over", 200u, 500u, dummy_task, &ctx);
    CHECK_EQ_INT(sched_init(&sched, tasks, 1u, 2000u), MKR_OK);
    hal_advance_us(1000u);
    CHECK_EQ_INT(sched_run_cycle(&sched, 2000u), MKR_ERR_TIMEOUT);
    CHECK_EQ_INT(tasks[0].budget_overrun_count, 1);
    CHECK_EQ_INT(tasks[0].deadline_miss_count, 1);
    CHECK_EQ_INT(tasks[0].max_exec_us, 600);
}

void test_watchdog_service(void)
{
    mkr_watchdog_t wd;

    hal_init();
    CHECK_EQ_INT(wd_init(&wd, 20u), MKR_OK);
    CHECK_EQ_INT(wd_init(&wd, 0u), MKR_ERR_INVALID);
    CHECK_EQ_INT(wd_init(NULL, 20u), MKR_ERR_INVALID);
    CHECK_EQ_INT(wd_service(&wd, false), MKR_ERR_DENIED);
    CHECK_EQ_INT(wd_rejected_service_count(&wd), 1);
    CHECK_EQ_INT(wd_service_count(&wd), 0);
    CHECK(!wd_expired(&wd));

    hal_advance_us(10000u);
    CHECK_EQ_INT(wd_service(&wd, true), MKR_OK);
    CHECK_EQ_INT(wd_service_count(&wd), 1);
    CHECK(!wd_expired(&wd));

    hal_advance_us(19999u);
    CHECK(!wd_expired(&wd));
    CHECK_EQ_INT(wd_service(&wd, true), MKR_OK);
    CHECK_EQ_INT(wd_service_count(&wd), 2);

    hal_advance_us(20000u);
    CHECK(wd_expired(&wd));
    CHECK_EQ_INT(wd_service(&wd, true), MKR_ERR_TIMEOUT);
    CHECK_EQ_INT(wd_service_count(&wd), 2);
    CHECK_EQ_INT(wd_rejected_service_count(&wd), 2);
    CHECK(wd_expired(NULL));
    CHECK_EQ_INT(wd_service_count(NULL), 0);
    CHECK_EQ_INT(wd_rejected_service_count(NULL), 0);
    CHECK_EQ_INT(wd_service(NULL, true), MKR_ERR_INVALID);
}
