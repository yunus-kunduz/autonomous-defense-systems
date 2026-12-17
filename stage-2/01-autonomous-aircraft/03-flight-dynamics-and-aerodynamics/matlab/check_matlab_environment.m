function info = check_matlab_environment()
%CHECK_MATLAB_ENVIRONMENT Report MATLAB/Simulink version and product availability.
% Run inside MATLAB to verify the licensed toolchain before running the P3
% Simulink model builder. GNU Octave does not provide Simulink.

info = struct();
info.is_octave = exist('OCTAVE_VERSION', 'builtin') ~= 0;
if info.is_octave
    info.matlab_version = OCTAVE_VERSION;
    info.tool_name = ['GNU Octave ' OCTAVE_VERSION];
else
    info.matlab_version = version();
    info.tool_name = ['MATLAB ' version()];
end
info.has_simulink = (exist('sim', 'builtin') ~= 0) || (exist('sim', 'file') ~= 0);
info.has_new_system = (exist('new_system', 'builtin') ~= 0) || (exist('new_system', 'file') ~= 0);

fprintf('Tool: %s\n', info.tool_name);
fprintf('Simulink available: %d\n', info.has_simulink);
if info.is_octave
    fprintf('Note: GNU Octave has no Simulink; run only the MATLAB-compatible numeric .m scripts here.\n');
else
    try
        v = ver('simulink');
        if ~isempty(v)
            fprintf('Simulink version: %s\n', v.Version);
        end
    catch
    end
end
end
