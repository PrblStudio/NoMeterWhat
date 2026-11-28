// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Prbl Studio
// Writes audio into shared memory so the NoMeterWhat app can read it.
// Layout (identical to capture.py on the Python side, little endian):
//   offset 0  : 8 bytes  "NMWAUD01"
//   offset 8  : uint32   sample rate
//   offset 12 : uint32   channels (always 2)
//   offset 16 : uint64   write_pos (total frames written; updated after the data)
//   offset 24 : uint32   capacity (frames)
//   offset 28 : uint32   reserved
//   offset 32 : float32  interleaved L/R ring buffer, capacity frames
#pragma once

#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <cstring>

#if defined(_WIN32)
 #define WIN32_LEAN_AND_MEAN
 #define NOMINMAX
 #include <windows.h>
#else
 #include <fcntl.h>
 #include <sys/mman.h>
 #include <sys/stat.h>
 #include <unistd.h>
#endif

class SharedAudioWriter
{
public:
    static constexpr uint32_t kCapacity = 65536;
    static constexpr size_t   kHeader   = 32;
    static constexpr size_t   kSize     = kHeader + (size_t) kCapacity * 2 * sizeof (float);
    static constexpr const char* kName  = "NMWAudio_v1";

    ~SharedAudioWriter() { close(); }

    // Create or open the shared memory (do not call from the audio thread)
    bool open()
    {
        if (base != nullptr)
            return true;
#if defined(_WIN32)
        handle = CreateFileMappingA (INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE,
                                     0, (DWORD) kSize, kName);
        if (handle == nullptr)
            return false;
        base = (uint8_t*) MapViewOfFile (handle, FILE_MAP_ALL_ACCESS, 0, 0, kSize);
        if (base == nullptr)
        {
            CloseHandle (handle);
            handle = nullptr;
            return false;
        }
#else   // macOS / Linux: a shared file mapped by both the plugin and the app
        const char* path = getenv ("NMW_SHM");
 #if defined(__APPLE__)
        const char* defPath = "/tmp/NMWAudio_v1.shm";
 #else
        const char* defPath = "/dev/shm/NMWAudio_v1";
 #endif
        fd = ::open (path != nullptr ? path : defPath, O_RDWR | O_CREAT, 0666);
        if (fd < 0)
            return false;
        fchmod (fd, 0666);   // let the app (another process) open it too
        struct stat st;
        if (fstat (fd, &st) != 0 || (size_t) st.st_size < kSize)
        {
            if (ftruncate (fd, (off_t) kSize) != 0)
            {
                ::close (fd);
                fd = -1;
                return false;
            }
        }
        void* p = mmap (nullptr, kSize, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        if (p == MAP_FAILED)
        {
            ::close (fd);
            fd = -1;
            return false;
        }
        base = (uint8_t*) p;
#endif
        return true;
    }

    void close()
    {
        if (base == nullptr)
            return;
#if defined(_WIN32)
        UnmapViewOfFile (base);
        CloseHandle (handle);
        handle = nullptr;
#else
        munmap (base, kSize);
        ::close (fd);
        fd = -1;
#endif
        base = nullptr;
    }

    bool isOpen() const { return base != nullptr; }

    // Call at start (or when the sample rate changes): writes the header, resets write_pos
    void begin (uint32_t sampleRate)
    {
        if (base == nullptr)
            return;
        pos = 0;
        storePos (0);
        std::memcpy (base, "NMWAUD01", 8);
        put32 (8, sampleRate);
        put32 (12, 2);
        put32 (24, kCapacity);
        put32 (28, 0);
        std::atomic_thread_fence (std::memory_order_release);
    }

    void setSampleRate (uint32_t sampleRate)
    {
        if (base != nullptr)
            put32 (8, sampleRate);
    }

    // Safe on the audio thread: no allocation, no locks. right may equal left (mono).
    void write (const float* left, const float* right, int numFrames)
    {
        if (base == nullptr || numFrames <= 0)
            return;
        float* ring = reinterpret_cast<float*> (base + kHeader);
        uint64_t p = pos;
        for (int i = 0; i < numFrames; ++i)
        {
            const uint32_t idx = (uint32_t) (p % kCapacity);
            ring[idx * 2]     = left[i];
            ring[idx * 2 + 1] = right[i];
            ++p;
        }
        pos = p;
        std::atomic_thread_fence (std::memory_order_release);   // write the data first, then publish the position
        storePos (p);
    }

private:
    void put32 (size_t offset, uint32_t v) { std::memcpy (base + offset, &v, 4); }
    void storePos (uint64_t v) { std::memcpy (base + 16, &v, 8); }

    uint8_t* base = nullptr;
    uint64_t pos = 0;
#if defined(_WIN32)
    HANDLE handle = nullptr;
#else
    int fd = -1;
#endif
};
