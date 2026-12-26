// Compares the port with libwebp on many files, by the bytes that both programs write.
//
//   cmp_many CLI REF REF_DEMUX JOBS "MODES" < LISTFILE
//
// For each file named in LISTFILE and each mode (still, anim, info, demux) it runs the port
// (`CLI MODE FILE /dev/stdout`) and libwebp (`REF MODE FILE /dev/stdout`, or
// `REF_DEMUX FILE /dev/stdout`) at the same time and compares the two streams as they come. It
// prints one line per difference: DIFF, ABORT (the port ended with a nonzero status), TIMEOUT
// (either ran for more than 60 s) or REFFAIL; and at the end the totals. Unlike test_one.sh it has
// no limit on the size of the picture: give it a list without the very large files.
//
//   clang -O2 -o runs_tmp/cmp_many tools/cmp_many.c
#define _GNU_SOURCE
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char** environ;
enum { SAME, DIFF, ABORT, TIMEOUT, REFFAIL, KINDS };
static const char* const kNames[KINDS] = {"SAME", "DIFF", "ABORT", "TIMEOUT", "REFFAIL"};
typedef struct { long next, count[8][KINDS], accepted[8]; } Shared;
typedef struct { pid_t pid; int fd; unsigned char buf[1 << 16]; size_t n; int end; } Prog;

static void start(Prog* p, char* const argv[]) {
  int fds[2];
  posix_spawn_file_actions_t a;
  if (pipe2(fds, O_CLOEXEC)) { perror("pipe"); exit(2); }
  posix_spawn_file_actions_init(&a);
  posix_spawn_file_actions_adddup2(&a, fds[1], 1);
  posix_spawn_file_actions_addopen(&a, 2, "/dev/null", O_WRONLY, 0);
  if (posix_spawn(&p->pid, argv[0], &a, NULL, argv, environ)) { perror(argv[0]); exit(2); }
  posix_spawn_file_actions_destroy(&a);
  close(fds[1]);
  p->fd = fds[0]; p->n = 0; p->end = 0;
}

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec + t.tv_nsec * 1e-9;
}

static int compare(char* const cli[], char* const ref[], int* accepted) {
  static Prog p[2];
  int st[2], same = 1, first = 1, late = 0;
  const double limit = now() + 60;
  start(&p[0], cli);
  start(&p[1], ref);
  while (!(p[0].end && p[1].end)) {
    struct pollfd f[2];
    size_t k;
    for (int i = 0; i < 2; ++i) {
      f[i].fd = (p[i].end || p[i].n == sizeof(p[i].buf)) ? -1 : p[i].fd;
      f[i].events = POLLIN;
    }
    if (now() > limit) { late = 1; break; }
    if (f[0].fd >= 0 || f[1].fd >= 0) poll(f, 2, 1000);
    for (int i = 0; i < 2; ++i) {
      if (f[i].fd >= 0 && (f[i].revents & (POLLIN | POLLHUP | POLLERR))) {
        const ssize_t r = read(p[i].fd, p[i].buf + p[i].n, sizeof(p[i].buf) - p[i].n);
        if (r <= 0) p[i].end = 1; else p[i].n += r;
      }
    }
    if (first && p[1].n >= 7) { *accepted = memmem(p[1].buf, 7, "OK", 2) != NULL; first = 0; }
    if (!same) { p[0].n = p[1].n = 0; continue; }
    k = p[0].n < p[1].n ? p[0].n : p[1].n;
    if (memcmp(p[0].buf, p[1].buf, k)) same = 0;
    for (int i = 0; i < 2; ++i) { memmove(p[i].buf, p[i].buf + k, p[i].n - k); p[i].n -= k; }
    if ((p[0].end && p[1].n) || (p[1].end && p[0].n)) same = 0;
  }
  for (int i = 0; i < 2; ++i) {
    if (late) kill(p[i].pid, SIGKILL);
    close(p[i].fd);
    waitpid(p[i].pid, &st[i], 0);
  }
  return late ? TIMEOUT : st[1] ? REFFAIL : st[0] ? ABORT : same ? SAME : DIFF;
}

int main(int argc, char** argv) {
  char *modes[8], *line = NULL, **files = NULL;
  size_t cap = 0;
  long n = 0, room = 0, bad = 0;
  int nm = 0;
  ssize_t len;
  if (argc != 6) { fprintf(stderr, "cmp_many CLI REF REF_DEMUX JOBS MODES < LIST\n"); return 2; }
  for (char* m = strtok(argv[5], " "); m && nm < 8; m = strtok(NULL, " ")) modes[nm++] = m;
  while ((len = getline(&line, &cap, stdin)) > 0) {
    if (line[len - 1] == '\n') line[len - 1] = 0;
    if (n == room) files = realloc(files, (room = room * 2 + 1024) * sizeof(*files));
    files[n++] = strdup(line);
  }
  Shared* const s = mmap(NULL, sizeof(*s), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
  for (int j = atoi(argv[4]); j > 0; --j) {
    if (fork()) continue;
    for (long i; (i = __atomic_fetch_add(&s->next, 1, __ATOMIC_RELAXED)) < n * nm;) {
      const int m = i % nm;
      char* const f = files[i / nm];
      char* const cli[] = {argv[1], modes[m], f, "/dev/stdout", NULL};
      char* const ref[] = {argv[2], modes[m], f, "/dev/stdout", NULL};
      char* const dem[] = {argv[3], f, "/dev/stdout", NULL};
      int accepted = 0;
      const int r = compare(cli, strcmp(modes[m], "demux") ? ref : dem, &accepted);
      __atomic_fetch_add(&s->count[m][r], 1, __ATOMIC_RELAXED);
      __atomic_fetch_add(&s->accepted[m], accepted, __ATOMIC_RELAXED);
      if (r != SAME) dprintf(1, "%s %s %s\n", kNames[r], modes[m], f);
    }
    _exit(0);
  }
  while (wait(NULL) > 0) {}
  for (int m = 0; m < nm; ++m) {
    printf("TOTAL %s:", modes[m]);
    for (int k = 0; k < KINDS; ++k) { printf(" %s %ld", kNames[k], s->count[m][k]); if (k) bad += s->count[m][k]; }
    printf(" (libwebp accepts %ld)\n", s->accepted[m]);
  }
  return bad != 0;
}
