; KARDON: остановить локальный backend перед заменой файлов.
; Иначе Windows блокирует _internal\python*.dll и обновление прерывается.
!macro NSIS_HOOK_PREINSTALL
  DetailPrint "Stopping KARDON local services..."
  nsExec::ExecToLog 'taskkill /F /IM kardon-desktop.exe /T'
  Sleep 900
  nsExec::ExecToLog 'taskkill /F /IM kardon-server.exe /T'
  Sleep 900
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  DetailPrint "Stopping KARDON local services..."
  nsExec::ExecToLog 'taskkill /F /IM kardon-server.exe /T'
  Sleep 500
!macroend
