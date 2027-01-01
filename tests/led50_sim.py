from pathlib import Path

src=Path(__file__).resolve().parents[1] / 'src'
tel=(src/'telink/main.c').read_text(encoding="utf-8")
switch=(src/'zigbee/switch_cluster.c').read_text(encoding="utf-8")
# Exercise the exact patched sleep branch, LED code and key-flash routine
# using a virtual clock. The host test does not execute MCU functions.
main=tel[tel.index('#if PM_ENABLE'):tel.index('int real_main(')]
press=switch[switch.index('static void switch_cluster_flash_indicator('):].split('\n}',1)[0]+'\n}'
block=tel[tel.index('        if (!tl_stackBusy()'):].split('\n#endif',1)[0]
code=r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include "base_components/network_indicator.h"
typedef uint32_t u32;
typedef struct ev_timer_event_t { u32 timeout; } ev_timer_event_t;
static network_indicator_t network_indicator;
static struct {hal_gpio_pin_t pin;} battery = {5};
static led_t leds[3];
static int gpio[3];
static ev_timer_event_t timers[3], nearest;
static int suspend_count, deep_count, high_z_count;
static unsigned duration, now;
static bool busy=false;
typedef struct { led_t *indicator_led; int relay_mode; } zigbee_switch_cluster;
#define ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED 1
#define switch_cluster_has_valid_relay(c) (false)
#define check(x) do { if(!(x)) {fprintf(stderr,"FAIL line %d %s\n",__LINE__,#x); exit(2);} } while(0)
void hal_gpio_set(hal_gpio_pin_t pin) {gpio[pin]=1;}
void hal_gpio_clear(hal_gpio_pin_t pin) {gpio[pin]=0;}
void hal_tasks_init(hal_task_t *task) {task->platform_struct.ev_timer_handle=NULL;}
void hal_tasks_schedule(hal_task_t *task, uint32_t delay) {
    led_t *led=task->arg;
    timers[led->pin].timeout=now+delay;
    task->platform_struct.ev_timer_handle=&timers[led->pin];
}
static ev_timer_event_t *ev_timer_nearestGet(void) {
    nearest.timeout=~0u;
    for(unsigned i=0;i<3;i++){
        ev_timer_event_t *t=leds[i].blink_task.platform_struct.ev_timer_handle;
        if(t && t->timeout-now<nearest.timeout) nearest.timeout=t->timeout-now;
    }
    return nearest.timeout==~0u?NULL:&nearest;
}
#define tl_stackBusy() busy
#define zb_isTaskDone() true
#define telink_gpio_hal_setup_wake_ups() ((void)0)
#define telink_gpio_to_pull_for_deep_retention() (++high_z_count)
#define drv_pm_lowPowerEnter() (++deep_count)
#define telink_gpio_reinit_after_deep_retention() ((void)0)
#define PM_SLEEP_MODE_SUSPEND 77
#define PM_WAKEUP_SRC_PAD 1
#define PM_WAKEUP_SRC_TIMER 2
static void drv_pm_sleep(unsigned m,unsigned w,unsigned ms) {
    check(m==77 && w==3 && ms); ++suspend_count;duration=ms;
}
''' + main + '\n' + press + '\nstatic void sleep_step(void){do {\n'+block+'\n} while(0);}\n'+r'''
static void fire(unsigned i){
    hal_task_t *t=&leds[i].blink_task;
    check(t->platform_struct.ev_timer_handle);
    check(t->platform_struct.ev_timer_handle->timeout==now);
    t->platform_struct.ev_timer_handle=NULL;
    t->handler(t->arg);
}
static void press(unsigned i){
    zigbee_switch_cluster c={&leds[i],1};switch_cluster_flash_indicator(&c);
}
int main(void){
    check(LED_PRESS_FLASH_MS==50);
    for(int i=0;i<3;i++){
        leds[i].pin=i;leds[i].on_high=1;
        network_indicator.leds[i]=&leds[i];
        led_init(&leds[i]);
    }
    sleep_step(); check(deep_count==1 && !suspend_count);
    press(0);check(gpio[0] && !gpio[1] && !gpio[2]);
    sleep_step();check(deep_count==1 && high_z_count==1 && suspend_count==0 && key_flash_active());
    busy=true; sleep_step();check(deep_count==1 && suspend_count==0);busy=false;
    now=20;press(1);sleep_step();check(deep_count==1 && gpio[0] && gpio[1]);
    now=50;sleep_step();check(suspend_count==0 && deep_count==1);
    fire(0);sleep_step();check(gpio[1] && !gpio[0] && key_flash_active() && deep_count==1);
    check(!leds[0].blink_task.platform_struct.ev_timer_handle);
    now=70;fire(1);sleep_step();check(!gpio[1] && deep_count==2);
    now=75;press(0);sleep_step();check(deep_count==2 && gpio[0]);
    now=125;fire(0);sleep_step();check(!gpio[0] && deep_count==3);
    press(2);sleep_step();check(gpio[2] && deep_count==3 && !suspend_count);
    now=175;fire(2);sleep_step();check(!gpio[2] && deep_count==4);
    led_on(&leds[2]);check(!key_flash_active());led_off(&leds[2]);
    led_blink(&leds[2],500,500,LED_BLINK_FOREVER);sleep_step();check(deep_count==5);
    now=675;fire(2);check(!gpio[2]);now=1175;fire(2);check(gpio[2] && !key_flash_active());
    press(0);leds[0].blink_task.platform_struct.ev_timer_handle=NULL;check(!key_flash_active());
    battery.pin=HAL_INVALID_PIN;sleep_step();check(deep_count==5 && duration==500);
    puts("PASS: 50 ms, overlapping keys, no trailing timer, rapid second press, all 3 GPIO, pairing, missing timer, idle, radio busy, non-battery");
    return 0;
}
'''
print(code)
