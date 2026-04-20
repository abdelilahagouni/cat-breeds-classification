// Elite Research Soundscape Controller
const soundscapeBtn = document.getElementById('soundscape-control');
const audio = document.getElementById('ambient-audio');
const audioIcon = document.getElementById('audio-icon');
const visualizer = document.querySelector('.audio-visualizer');

if(soundscapeBtn && audio) {
    soundscapeBtn.addEventListener('click', () => {
        if (audio.paused) {
            audio.play();
            audioIcon.className = 'fas fa-pause';
            visualizer.style.display = 'flex';
        } else {
            audio.pause();
            audioIcon.className = 'fas fa-play';
            visualizer.style.display = 'none';
        }
    });
}

// Webcam Capture Module (Pro Feature #6)
const startWebcamBtn = document.getElementById('start-webcam');
const webcamContainer = document.getElementById('webcam-container');
const video = document.getElementById('webcam-video');
const canvas = document.getElementById('webcam-canvas');
const captureBtn = document.getElementById('capture-photo');

if(startWebcamBtn) {
    startWebcamBtn.addEventListener('click', async () => {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ video: true });
            video.srcObject = stream;
            webcamContainer.style.display = 'block';
            startWebcamBtn.style.display = 'none';
        } catch (err) {
            console.error("Webcam error:", err);
            alert("Could not access camera module. Please check permissions.");
        }
    });

    captureBtn.addEventListener('click', () => {
        const context = canvas.getContext('2d');
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        
        canvas.toBlob((blob) => {
            const file = new File([blob], "webcam_capture.jpg", { type: "image/jpeg" });
            const dataTransfer = new DataTransfer();
            dataTransfer.items.add(file);
            fileInput.files = dataTransfer.files;
            
            // Stop stream
            video.srcObject.getTracks().forEach(track => track.stop());
            webcamContainer.style.display = 'none';
            
            // Auto submit
            document.querySelector('.glass-panel form').submit();
        }, 'image/jpeg');
    });
}
