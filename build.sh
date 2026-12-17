#!/bin/bash

rm -rf build dist *.spec
pyinstaller --onefile --windowed nfo_manager.py
cp dist/nfo_manager /home/nikolay/bin/nfo_manager
rm -rf build dist *.spec
