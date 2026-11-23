// HMCL.app 入口：原生小程序把 launcher.sh 作为子进程拉起并等待。
// 目的：让 macOS 把 HMCL 和它启动的游戏都算在 HMCL.app 头上（读到 Info.plist 的麦克风声明），
// 原来的脚本 exec java 会让系统把 java 当成负责方，麦克风请求不弹窗、录到静音。
#include <spawn.h>
#include <sys/wait.h>
#include <mach-o/dyld.h>
#include <libgen.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern char **environ;
int main(void) {
    char exe[PATH_MAX], real[PATH_MAX], script[PATH_MAX];
    uint32_t n = sizeof exe;
    if (_NSGetExecutablePath(exe, &n) != 0 || !realpath(exe, real)) return 1;
    snprintf(script, sizeof script, "%s/launcher.sh", dirname(real));
    char *argv[] = {"/bin/sh", script, NULL};
    pid_t pid; int st = 0;
    if (posix_spawn(&pid, "/bin/sh", NULL, NULL, argv, environ) != 0) return 1;
    waitpid(pid, &st, 0);
    return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
