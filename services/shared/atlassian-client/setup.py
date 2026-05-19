"""Setup for atlassian-client shared library."""

from setuptools import find_packages, setup

setup(
    name="atlassian-client",
    version="0.1.0",
    description="Shared Atlassian integration client for IA Factory agents",
    author="IA Factory Team",
    packages=find_packages(),
    install_requires=[
        "httpx>=0.24.0",
    ],
    python_requires=">=3.11",
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3.11",
    ],
)

