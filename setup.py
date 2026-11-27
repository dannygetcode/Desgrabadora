from setuptools import setup, find_packages

setup(
    name="desgrabador",
    version="0.1.0",
    description="Herramienta CLI para transcripción de audio/video",
    author="dannygetcode",
    url="https://github.com/dannygetcode/Desgrabadora",
    python_requires=">=3.10",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "yt-dlp",
        "openai-whisper",
    ],
    extras_require={
        "voz": ["demucs"],
    },
    entry_points={
        "console_scripts": [
            "desgrabador=desgrabador.cli:main",
        ],
    },
)
