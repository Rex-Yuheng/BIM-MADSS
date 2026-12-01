function k = tv_key(pid)
%TV_KEY  Field name jsondecode gives a catalogue key (permanent id such as EW-INSL-023).
k = matlab.lang.makeValidName(pid);
end
