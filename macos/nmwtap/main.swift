// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Prbl Studio
//
// nmwtap: captures the macOS system audio with a Core Audio process tap (macOS 14.2+),
// no virtual audio driver needed.
//
// Output on stdout (binary):
//   line 1 (text):  "NMWTAP1 <sampleRate> 2\n"
//   then:           interleaved float32 stereo frames (L, R, L, R, ...), forever
// Errors go to stderr as one line starting with "NMWTAP-ERROR: ", then exit code != 0.

import Foundation
import CoreAudio
import AudioToolbox

setvbuf(stderr, nil, _IONBF, 0)
signal(SIGPIPE, SIG_IGN)

func fail(_ message: String, _ code: Int32 = 1) -> Never {
    let line = "NMWTAP-ERROR: " + message + "\n"
    fputs(line, stderr)
    exit(code)
}

func writeAll(_ ptr: UnsafeRawPointer, _ total: Int) {
    var off = 0
    while off < total {
        let n = write(1, ptr + off, total - off)
        if n < 0 {
            if errno == EINTR { continue }
            exit(0)                      // the reader is gone (the app closed): quit quietly
        }
        if n == 0 { exit(0) }
        off += n
    }
}

func defaultOutputUID() -> String? {
    var devID = AudioDeviceID(0)
    var size = UInt32(MemoryLayout<AudioDeviceID>.size)
    var addr = AudioObjectPropertyAddress(
        mSelector: kAudioHardwarePropertyDefaultSystemOutputDevice,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain)
    guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size, &devID) == noErr,
          devID != 0 else { return nil }

    var uidAddr = AudioObjectPropertyAddress(
        mSelector: kAudioDevicePropertyDeviceUID,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain)
    var uid: CFString? = nil
    var usize = UInt32(MemoryLayout<CFString?>.size)
    let st = withUnsafeMutablePointer(to: &uid) { p in
        AudioObjectGetPropertyData(devID, &uidAddr, 0, nil, &usize, p)
    }
    guard st == noErr, let u = uid else { return nil }
    return u as String
}

// ---- 1. the tap (all system audio, stereo mixdown, nothing muted) ----
let tapDesc = CATapDescription(stereoGlobalTapButExcludeProcesses: [])
let tapUUID = UUID()
tapDesc.uuid = tapUUID
tapDesc.name = "NoMeterWhat tap"
tapDesc.muteBehavior = .unmuted
tapDesc.isPrivate = true

var tapID = AudioObjectID(kAudioObjectUnknown)
var status = AudioHardwareCreateProcessTap(tapDesc, &tapID)
if status != noErr {
    fail("cannot create the audio tap (OSStatus \(status)). Allow NoMeterWhat under System Settings > Privacy & Security > Screen & System Audio Recording > System Audio Recording Only.")
}

// ---- 2. the tap's format ----
var fmtAddr = AudioObjectPropertyAddress(
    mSelector: kAudioTapPropertyFormat,
    mScope: kAudioObjectPropertyScopeGlobal,
    mElement: kAudioObjectPropertyElementMain)
var asbd = AudioStreamBasicDescription()
var fsize = UInt32(MemoryLayout<AudioStreamBasicDescription>.size)
status = AudioObjectGetPropertyData(tapID, &fmtAddr, 0, nil, &fsize, &asbd)
if status != noErr || asbd.mSampleRate <= 0 {
    AudioHardwareDestroyProcessTap(tapID)
    fail("cannot read the tap format (OSStatus \(status))")
}
let sampleRate = Int(asbd.mSampleRate)

// ---- 3. a private aggregate device that contains the tap ----
var aggDesc: [String: Any] = [
    kAudioAggregateDeviceNameKey: "NoMeterWhat tap device",
    kAudioAggregateDeviceUIDKey: UUID().uuidString,
    kAudioAggregateDeviceIsPrivateKey: true,
    kAudioAggregateDeviceIsStackedKey: false,
    kAudioAggregateDeviceTapAutoStartKey: true,
    kAudioAggregateDeviceTapListKey: [[
        kAudioSubTapUIDKey: tapUUID.uuidString,
        kAudioSubTapDriftCompensationKey: true
    ]]
]
if let outUID = defaultOutputUID() {
    aggDesc[kAudioAggregateDeviceMainSubDeviceKey] = outUID
    aggDesc[kAudioAggregateDeviceSubDeviceListKey] = [[kAudioSubDeviceUIDKey: outUID]]
}

var aggID = AudioObjectID(kAudioObjectUnknown)
status = AudioHardwareCreateAggregateDevice(aggDesc as CFDictionary, &aggID)
if status != noErr {
    AudioHardwareDestroyProcessTap(tapID)
    fail("cannot create the aggregate device (OSStatus \(status))")
}

func cleanup() {
    AudioDeviceStop(aggID, nil)
    AudioHardwareDestroyAggregateDevice(aggID)
    AudioHardwareDestroyProcessTap(tapID)
}

// ---- 4. read audio, write stereo float32 to stdout ----
var outBuf = [Float](repeating: 0, count: 16384)

func handle(_ inData: UnsafePointer<AudioBufferList>) {
    let list = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: inData))
    if list.count == 0 { return }
    var frames = 0

    if list.count == 1 {
        // interleaved (the usual case): one buffer with N channels
        let b = list[0]
        let ch = Int(b.mNumberChannels)
        guard let data = b.mData, ch > 0 else { return }
        frames = Int(b.mDataByteSize) / (MemoryLayout<Float>.size * ch)
        if frames == 0 { return }
        if outBuf.count < frames * 2 { outBuf = [Float](repeating: 0, count: frames * 2) }
        let p = data.assumingMemoryBound(to: Float.self)
        for i in 0..<frames {
            let l = p[i * ch]
            outBuf[2 * i] = l
            outBuf[2 * i + 1] = ch >= 2 ? p[i * ch + 1] : l
        }
    } else {
        // non-interleaved: one buffer per channel
        let b0 = list[0]
        let b1 = list[1]
        guard let d0 = b0.mData, let d1 = b1.mData else { return }
        frames = Int(min(b0.mDataByteSize, b1.mDataByteSize)) / MemoryLayout<Float>.size
        if frames == 0 { return }
        if outBuf.count < frames * 2 { outBuf = [Float](repeating: 0, count: frames * 2) }
        let pl = d0.assumingMemoryBound(to: Float.self)
        let pr = d1.assumingMemoryBound(to: Float.self)
        for i in 0..<frames {
            outBuf[2 * i] = pl[i]
            outBuf[2 * i + 1] = pr[i]
        }
    }

    outBuf.withUnsafeBytes { raw in
        if let base = raw.baseAddress { writeAll(base, frames * 2 * MemoryLayout<Float>.size) }
    }
}

// header first, then start the audio
let header = "NMWTAP1 \(sampleRate) 2\n"
header.withCString { writeAll($0, strlen($0)) }

let ioQueue = DispatchQueue(label: "studio.prbl.nometerwhat.tap", qos: .userInteractive)
var procID: AudioDeviceIOProcID? = nil
status = AudioDeviceCreateIOProcIDWithBlock(&procID, aggID, ioQueue) { _, inData, _, _, _ in
    handle(inData)
}
if status != noErr || procID == nil {
    cleanup()
    fail("cannot create the audio callback (OSStatus \(status))")
}
status = AudioDeviceStart(aggID, procID)
if status != noErr {
    cleanup()
    fail("cannot start the audio capture (OSStatus \(status))")
}

// quit cleanly on SIGTERM / SIGINT
var sources: [DispatchSourceSignal] = []
for sig in [SIGTERM, SIGINT] {
    signal(sig, SIG_IGN)
    let s = DispatchSource.makeSignalSource(signal: sig, queue: .main)
    s.setEventHandler {
        cleanup()
        exit(0)
    }
    s.resume()
    sources.append(s)
}

dispatchMain()
