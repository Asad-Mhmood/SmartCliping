from setuptools import setup

setup(
    name="clip-strategist-agent",
    version="0.1.0",
    packages=["agent"],
    package_dir={"agent": "."},
    install_requires=[
        "openai>=1.0.0",
    ],
)
