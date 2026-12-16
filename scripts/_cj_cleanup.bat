@echo off
cd /d E:\Rajkumar\eccentric-footing\CODE-JUNCTION
del /f /q "CREAT.txt" 2>nul
del /f /q "due done.txt" 2>nul
del /f /q "due instructions in codex.txt" 2>nul
del /f /q "VEN16.txt" 2>nul
del /f /q "VEN17.txt" 2>nul
del /f /q "Txt.txt" 2>nul
echo DELETED non-GEN txt files
dir /b *.txt 2>nul
