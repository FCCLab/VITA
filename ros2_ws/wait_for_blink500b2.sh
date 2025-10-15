#!/bin/bash

# Wait for network connectivity and Blink500B2 microphone to be available
echo "🔍 Waiting for network connectivity and Blink500B2 microphone to become available..."

# Wait for network connectivity
echo "🌐 Checking network connectivity..."
while ! ping -c 1 -W 1 8.8.8.8 > /dev/null 2>&1; do
    echo "⏳ Waiting for network connectivity..."
    sleep 2
done
echo "✅ Network connectivity confirmed"

# Wait for VITA server connectivity
echo "🌐 Checking VITA server connectivity..."
while ! ping -c 1 -W 1 10.1.101.37 > /dev/null 2>&1; do
    echo "⏳ Waiting for VITA server connectivity (10.1.101.37)..."
    sleep 2
done
echo "✅ VITA server connectivity confirmed"

# Wait for ALSA to be ready
while [ ! -f /proc/asound/cards ]; do
    echo "⏳ Waiting for ALSA to initialize..."
    sleep 1
done

# Wait for Blink500B2 card to appear
while ! grep -q "Blink500B2" /proc/asound/cards; do
    echo "⏳ Waiting for Blink500B2 card to be detected..."
    sleep 1
done

# Wait for PulseAudio to be ready
while ! pgrep -f "pulseaudio" > /dev/null; do
    echo "⏳ Waiting for PulseAudio to start..."
    sleep 1
done

# Wait for PyAudio to be able to detect the device
echo "🔍 Verifying Blink500B2 is accessible via PyAudio..."
python3 -c "
import pyaudio
import time
max_attempts = 30
for attempt in range(max_attempts):
    try:
        p = pyaudio.PyAudio()
        found = False
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if 'Blink500B2' in info['name']:
                print(f'✅ Blink500B2 found: {info[\"name\"]} (index: {i})')
                found = True
                break
        p.terminate()
        if found:
            exit(0)
        else:
            print(f'⏳ Attempt {attempt + 1}/{max_attempts}: Blink500B2 not yet accessible via PyAudio')
            time.sleep(1)
    except Exception as e:
        print(f'⏳ Attempt {attempt + 1}/{max_attempts}: PyAudio error: {e}')
        time.sleep(1)
print('❌ Blink500B2 not accessible after 30 attempts')
exit(1)
"

if [ $? -eq 0 ]; then
    echo "✅ Blink500B2 microphone is ready!"
    exit 0
else
    echo "❌ Blink500B2 microphone not ready after waiting"
    exit 1
fi
