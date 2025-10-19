#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <string.h>

int main() {
    printf("🧠 Simple System Call Test Program Started (PID = %d)\n", getpid());
    fflush(stdout);

    // Step 1: Open and read a small file
    int fd = open("/etc/hostname", O_RDONLY);
    if (fd != -1) {
        char buf[64];
        ssize_t n = read(fd, buf, sizeof(buf) - 1);
        if (n > 0) {
            buf[n] = '\0';
            printf("Read %zd bytes from /etc/hostname\n", n);
        }
        close(fd);
    }

    // Step 2: Create and write to a temporary file slowly
    int temp_fd = open("demo_output.txt", O_CREAT | O_WRONLY | O_TRUNC, 0644);
    if (temp_fd == -1) {
        perror("open");
        return 1;
    }

    // Step 3: Loop with simple write + sleep calls
    for (int i = 1; i <= 12; ++i) {
        char msg[64];
        snprintf(msg, sizeof(msg), "Tick %02d: writing to demo_output.txt\n", i);
        write(temp_fd, msg, strlen(msg)); // generates 'write' syscall
        printf("Loop %d done.\n", i);
        fflush(stdout);
        sleep(5);  // wait 5 seconds — makes visualization slow and smooth
    }

    close(temp_fd);

    printf("✅ Program Finished (PID = %d)\n", getpid());
    return 0;
}

