from setuptools import setup

setup(
    name="clip-strategist-schemas",
    version="0.1.0",
    packages=["schemas"],
    package_dir={"schemas": "."},
    install_requires=[
        "pydantic>=2.10.0",
    ],
)
