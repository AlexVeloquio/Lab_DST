%% ASIGNACIÓN: MODELADO CINEMÁTICO SOFIA - CON ROTACIÓN DINÁMICA
% Simula 16 módulos SOFIA siguiendo un punto móvil p(t)
% LOS HEXÁGONOS ROTAN SEGÚN q1 y q2 EN TIEMPO REAL
%
% Esta versión añade:
%   - Registro de q1 y q2 antes de saturación.
%   - Conteo de saturaciones a +/-45°.
%   - Detección y conteo de singularidades.
%   - Error angular medio y máximo.
%   - Localización del peor caso.
%   - Gráfica e_theta(t).
%   - Casos límite u = [+/-1, 0, 0]^T.
%   - Capturas exactamente en t = 6, 12, 18 y 24 s.
%
% Corte 1 - sOFIa / LabDST

clear; clc; close all;

fprintf('╔════════════════════════════════════════════════════════════════╗\n');
fprintf('║   ASIGNACIÓN: Modelado Cinemático de Unidad SOFIA (Asign.1)   ║\n');
fprintf('║            CON ROTACIÓN DINÁMICA DE HEXÁGONOS                 ║\n');
fprintf('╚════════════════════════════════════════════════════════════════╝\n\n');

%% ===== REQUISITO a): DEFINIR ARREGLO DE MÓDULOS =====
fprintf('a) DEFINIR ARREGLO: Posiciones y orientaciones de 16 módulos\n');
fprintf('─────────────────────────────────────────────────────────────────\n\n');

% CONFIGURACIÓN DE HEXÁGONOS EN PANAL
params.num_hexagons = 16;
params.hex_pitch = 0.12;
params.hex_height = 0.00;

% Parámetros cinemáticos
params.z1_2 = 0.020;
params.z2_3 = 0.030;
params.q1_max = deg2rad(45);
params.q2_max = deg2rad(45);
params.q1_min = -deg2rad(45);
params.q2_min = -deg2rad(45);

% DISPOSICIÓN EN PANAL
hex_pitch = params.hex_pitch;
v_spacing = hex_pitch * sqrt(3) / 2;

% Acomodo de los 16 hexágonos
pos(1,:)  = [0.5*hex_pitch, v_spacing, 0];
pos(2,:)  = [1.5*hex_pitch, v_spacing, 0];
pos(3,:)  = [2.5*hex_pitch, v_spacing, 0];
pos(4,:)  = [3.5*hex_pitch, v_spacing, 0];

pos(5,:)  = [0.00,        2*v_spacing, 0];
pos(6,:)  = [hex_pitch,   2*v_spacing, 0];
pos(7,:)  = [2*hex_pitch, 2*v_spacing, 0];
pos(8,:)  = [3*hex_pitch, 2*v_spacing, 0];

pos(9,:)  = [0.5*hex_pitch, 3*v_spacing, 0];
pos(10,:) = [1.5*hex_pitch, 3*v_spacing, 0];
pos(11,:) = [2.5*hex_pitch, 3*v_spacing, 0];
pos(12,:) = [3.5*hex_pitch, 3*v_spacing, 0];

pos(13,:) = [0.00,        4*v_spacing, 0];
pos(14,:) = [hex_pitch,   4*v_spacing, 0];
pos(15,:) = [2*hex_pitch, 4*v_spacing, 0];
pos(16,:) = [3*hex_pitch, 4*v_spacing, 0];

hex_positions = pos;

% Orientación inicial
hex_orientations = zeros(params.num_hexagons, 3);

% Centrar panal
center = mean(hex_positions, 1);
hex_positions = hex_positions - center;

hex_labels = {
    '1'; '2'; '3'; '4';
    '5'; '6'; '7'; '8';
    '9'; '10'; '11'; '12';
    '13'; '14'; '15'; '16'
};

assignin('base', 'params', params);
assignin('base', 'hex_positions', hex_positions);
assignin('base', 'hex_orientations', hex_orientations);
assignin('base', 'hex_labels', hex_labels);

% Visualizar panal inicial
figure('Name', 'Hexagon Array Layout', ...
       'NumberTitle', 'off', ...
       'Position', [100 100 900 700]);

hold on;
grid on;
axis equal;

for i = 1:params.num_hexagons
    pos_i = hex_positions(i,:);
    angles = linspace(0, 2*pi, 7);
    hex_radius_layout = params.hex_pitch / 2 * 0.8;

    hex_x = pos_i(1) + hex_radius_layout * cos(angles);
    hex_y = pos_i(2) + hex_radius_layout * sin(angles);

    plot(hex_x, hex_y, 'b-', 'LineWidth', 2);

    text(pos_i(1), pos_i(2), sprintf('H%d\n%s', i, hex_labels{i}), ...
        'HorizontalAlignment', 'center', ...
        'VerticalAlignment', 'middle', ...
        'FontSize', 8, ...
        'FontWeight', 'bold');

    plot(pos_i(1), pos_i(2), 'ro', ...
        'MarkerSize', 6, ...
        'MarkerFaceColor', 'r');
end

xlabel('X (m)');
ylabel('Y (m)');
title('Disposition of 16 Hexagons in a Honeycomb Pattern', ...
      'FontSize', 12, ...
      'FontWeight', 'bold');

fprintf('✓ Arreglo definido:\n');
fprintf('  • 16 módulos en panal hexagonal (4-4-4-4)\n');
fprintf('  • Dimensiones: z₁,₂ = 0.020 m, z₂,₃ = 0.030 m\n\n');

z1_2 = params.z1_2; %#ok<NASGU>
z2_3 = params.z2_3; %#ok<NASGU>
q_max = params.q1_max; %#ok<NASGU>

%% ===== REQUISITO b): DEFINIR TRAYECTORIA p(t) =====
fprintf('b) DEFINIR TRAYECTORIA p(t) del punto móvil\n');
fprintf('─────────────────────────────────────────────────────────────────\n\n');

radius_p = 0.15;
height_p = 0.40;
center_x_p = 0.0;
center_y_p = 0.0;
omega_p = 0.3;

fprintf('✓ Trayectoria circular:\n');
fprintf('  • p(t) = [%.2f + %.2f·cos(%.2f·t), %.2f + %.2f·sin(%.2f·t), %.2f]ᵀ\n', ...
    center_x_p, radius_p, omega_p, ...
    center_y_p, radius_p, omega_p, ...
    height_p);
fprintf('  • Período: %.2f segundos\n\n', 2*pi/omega_p);

% Parámetros de simulación
t_total = 25;
dt = 0.4;
t = 0:dt:t_total;
n_frames = length(t);

fprintf('Duración nominal: %.1f s\n', t_total);
fprintf('Último instante simulado: %.1f s\n', t(end));
fprintf('Paso temporal: %.1f s\n', dt);
fprintf('Frames: %d\n\n', n_frames);

%% ===== REQUISITO c): CINEMÁTICA INVERSA =====
fprintf('c) IMPLEMENTAR CINEMÁTICA INVERSA\n');
fprintf('─────────────────────────────────────────────────────────────────\n\n');

fprintf('Calculando q₁, q₂ para cada módulo...\n\n');

q1_traj = zeros(params.num_hexagons, n_frames);
q2_traj = zeros(params.num_hexagons, n_frames);
r2p_direction = zeros(params.num_hexagons, 3, n_frames);

% Variables adicionales para evaluación del microtest
q1_raw_traj = zeros(params.num_hexagons, n_frames);
q2_raw_traj = zeros(params.num_hexagons, n_frames);

sat_q1 = false(params.num_hexagons, n_frames);
sat_q2 = false(params.num_hexagons, n_frames);
singularity_flag = false(params.num_hexagons, n_frames);

for frame = 1:n_frames
    time = t(frame);

    angle_p = omega_p * time;
    target = [
        center_x_p + radius_p * cos(angle_p);
        center_y_p + radius_p * sin(angle_p);
        height_p
    ];

    for i = 1:params.num_hexagons
        hex_pos = hex_positions(i, :)';
        r2p = target - hex_pos;
        r2p_norm = norm(r2p);

        if r2p_norm < 1e-12
            r2p_hat = [0; 0; 1];
        else
            r2p_hat = r2p / r2p_norm;
        end

        r2p_direction(i, :, frame) = r2p_hat';

        ux = r2p_hat(1);
        uy = r2p_hat(2);
        uz = r2p_hat(3);

        % ===== CINEMÁTICA INVERSA SIN RESTRICCIÓN =====
        q2_raw = asin(max(-1, min(1, ux)));

        % Singularidad:
        % |ux| = 1 => uy = uz = 0 y q1 no queda determinado.
        % Criterio adoptado: mantener la última pose válida de q1.
        % En el primer frame se usa la pose neutra q1 = 0.
        if hypot(uy, uz) < 1e-9
            singularity_flag(i, frame) = true;

            if frame > 1
                q1_raw = q1_traj(i, frame-1);
            else
                q1_raw = 0;
            end
        else
            q1_raw = atan2(-uy, uz);
        end

        % Guardar valores ANTES de aplicar límites
        q1_raw_traj(i, frame) = q1_raw;
        q2_raw_traj(i, frame) = q2_raw;

        % Detectar si fue necesaria saturación
        sat_q1(i, frame) = ...
            (q1_raw < params.q1_min) || (q1_raw > params.q1_max);

        sat_q2(i, frame) = ...
            (q2_raw < params.q2_min) || (q2_raw > params.q2_max);

        % ===== REQUISITO d): APLICAR RESTRICCIÓN FÍSICA =====
        q1 = max(params.q1_min, min(params.q1_max, q1_raw));
        q2 = max(params.q2_min, min(params.q2_max, q2_raw));

        q1_traj(i, frame) = q1;
        q2_traj(i, frame) = q2;
    end
end

fprintf('✓ Cinemática inversa: q₁ = atan2(-uᵧ, u_z), q₂ = arcsin(uₓ)\n');
fprintf('✓ Restricción: q₁, q₂ ∈ [-45°, 45°]\n\n');

%% ===== REQUISITO e): VERIFICACIÓN =====
fprintf('e) VERIFICAR que r̂₂,₃ apunta hacia p\n');
fprintf('─────────────────────────────────────────────────────────────────\n\n');

angle_error = zeros(params.num_hexagons, n_frames);

for frame = 1:n_frames
    time = t(frame);

    angle_p = omega_p * time;
    target = [
        center_x_p + radius_p * cos(angle_p);
        center_y_p + radius_p * sin(angle_p);
        height_p
    ];

    for i = 1:params.num_hexagons
        r2p_real = target - hex_positions(i,:)';
        r2p_norm = norm(r2p_real);

        if r2p_norm < 1e-12
            r2p_real_hat = [0; 0; 1];
        else
            r2p_real_hat = r2p_real / r2p_norm;
        end

        % Reconstruir la dirección REAL alcanzada por el módulo a partir
        % de los ángulos q1 y q2 ya restringidos.
        %
        % Para R = Rx(q1)*Ry(q2), la dirección local +z transformada es:
        %
        % [ sin(q2);
        %  -cos(q2)sin(q1);
        %   cos(q1)cos(q2) ]

        q1 = q1_traj(i, frame);
        q2 = q2_traj(i, frame);

        r23_hat = [
            sin(q2);
           -cos(q2)*sin(q1);
            cos(q1)*cos(q2)
        ];

        r23_hat = r23_hat / norm(r23_hat);

        cos_angle = dot(r23_hat, r2p_real_hat);
        cos_angle = max(-1, min(1, cos_angle));

        angle_error(i, frame) = acos(cos_angle) * 180/pi;
    end
end

%% ===== RESULTADOS CUANTITATIVOS DEL MICROTEST =====
mean_error = mean(angle_error(:));
max_error = max(angle_error(:));

% Ubicación del error máximo
[max_error_value, max_idx] = max(angle_error(:));
[max_module, max_frame] = ind2sub(size(angle_error), max_idx);
max_error_time = t(max_frame);

% Saturaciones
sat_any = sat_q1 | sat_q2;

total_samples = numel(sat_any);
num_sat_samples = sum(sat_any(:));
sat_sample_percent = 100 * num_sat_samples / total_samples;

frames_with_sat = sum(any(sat_any, 1));
sat_frame_percent = 100 * frames_with_sat / n_frames;

num_sat_q1 = sum(sat_q1(:));
num_sat_q2 = sum(sat_q2(:));

% Singularidades
num_singular_samples = sum(singularity_flag(:));
frames_with_singularity = sum(any(singularity_flag, 1));
singularity_frame_percent = 100 * frames_with_singularity / n_frames;

% Rangos realmente solicitados por la IK
q1_raw_deg = rad2deg(q1_raw_traj);
q2_raw_deg = rad2deg(q2_raw_traj);

fprintf('\n');
fprintf('╔════════════════════════════════════════════════════════════════╗\n');
fprintf('║                RESULTADOS DEL MICROTEST CINEMÁTICO            ║\n');
fprintf('╚════════════════════════════════════════════════════════════════╝\n\n');

fprintf('Muestras analizadas:\n');
fprintf('  • Módulos:                  %d\n', params.num_hexagons);
fprintf('  • Cuadros:                  %d\n', n_frames);
fprintf('  • Estados módulo-cuadro:    %d\n\n', total_samples);

fprintf('Error angular e_theta:\n');
fprintf('  • Error promedio:           %.9f°\n', mean_error);
fprintf('  • Error máximo:             %.9f°\n', max_error);
fprintf('  • Máximo en módulo:         %d\n', max_module);
fprintf('  • Cuadro del máximo:        %d\n', max_frame);
fprintf('  • Tiempo del máximo:        %.1f s\n\n', max_error_time);

fprintf('Saturación ±45°:\n');
fprintf('  • Estados saturados:        %d / %d\n', ...
    num_sat_samples, total_samples);
fprintf('  • Porcentaje estados:       %.3f %%\n', sat_sample_percent);
fprintf('  • Cuadros con saturación:   %d / %d\n', ...
    frames_with_sat, n_frames);
fprintf('  • Porcentaje de cuadros:    %.3f %%\n', sat_frame_percent);
fprintf('  • Saturaciones q1:          %d\n', num_sat_q1);
fprintf('  • Saturaciones q2:          %d\n\n', num_sat_q2);

fprintf('Singularidades en trayectoria nominal:\n');
fprintf('  • Estados singulares:       %d\n', num_singular_samples);
fprintf('  • Cuadros afectados:        %d / %d\n', ...
    frames_with_singularity, n_frames);
fprintf('  • Porcentaje de cuadros:    %.3f %%\n\n', ...
    singularity_frame_percent);

fprintf('Rango solicitado por la cinemática inversa:\n');
fprintf('  • q1: [%.6f°, %.6f°]\n', ...
    min(q1_raw_deg(:)), max(q1_raw_deg(:)));
fprintf('  • q2: [%.6f°, %.6f°]\n\n', ...
    min(q2_raw_deg(:)), max(q2_raw_deg(:)));

% Guardar resultados resumidos en una tabla CSV para uso posterior
mean_error_frame = mean(angle_error, 1)';
max_error_frame = max(angle_error, [], 1)';
modules_saturated_frame = sum(sat_any, 1)';
singular_modules_frame = sum(singularity_flag, 1)';

microtest_table = table( ...
    t', ...
    mean_error_frame, ...
    max_error_frame, ...
    modules_saturated_frame, ...
    singular_modules_frame, ...
    'VariableNames', { ...
        'time_s', ...
        'mean_angular_error_deg', ...
        'max_angular_error_deg', ...
        'saturated_modules', ...
        'singular_modules' ...
    });

writetable(microtest_table, 'microtest_metrics.csv');

%% ===== GRÁFICA DEL ERROR ANGULAR =====
fig_error = figure( ...
    'Name', 'Angular Error Microtest', ...
    'NumberTitle', 'off', ...
    'Position', [150 150 1000 650]);

hold on;
grid on;

% Error individual de los 16 módulos
for i = 1:params.num_hexagons
    plot(t, angle_error(i,:), ...
        'LineWidth', 0.8, ...
        'HandleVisibility', 'off');
end

% Estadísticos por cuadro
plot(t, mean_error_frame, 'k-', ...
    'LineWidth', 2.2, ...
    'DisplayName', 'Mean error');

plot(t, max_error_frame, 'r--', ...
    'LineWidth', 2.2, ...
    'DisplayName', 'Maximum error');

xlabel('Time (s)');
ylabel('Angular error e_\theta (deg)');
title('Angular Pointing Error of the 16 sOFIa Modules');
legend('Location', 'best');

exportgraphics(fig_error, ...
    'angular_error_microtest.png', ...
    'Resolution', 300);

fprintf('✓ Gráfica guardada: angular_error_microtest.png\n');
fprintf('✓ Datos guardados:  microtest_metrics.csv\n\n');

%% ===== CASOS LÍMITE DE SINGULARIDAD =====
% u = [+1 0 0]^T y u = [-1 0 0]^T provocan |ux| = 1.
% En ambos casos q1 queda indeterminado y q2 = +/-90° antes del clip.
% Se usa q1 = 0 como pose neutra en esta prueba aislada.

fprintf('CASOS LÍMITE DE SINGULARIDAD:\n');
fprintf('─────────────────────────────────────────────────────────────────\n');

u_limit_cases = [
     1  0  0;
    -1  0  0
]';

limit_case_error = zeros(1, size(u_limit_cases, 2));

for case_idx = 1:size(u_limit_cases, 2)

    u_test = u_limit_cases(:, case_idx);

    ux = u_test(1);
    uy = u_test(2);
    uz = u_test(3);

    q2_test_raw = asin(max(-1, min(1, ux)));
    singular_test = hypot(uy, uz) < 1e-9;

    if singular_test
        q1_test_raw = 0;
    else
        q1_test_raw = atan2(-uy, uz);
    end

    q1_test = max(params.q1_min, ...
                  min(params.q1_max, q1_test_raw));

    q2_test = max(params.q2_min, ...
                  min(params.q2_max, q2_test_raw));

    r23_test = [
        sin(q2_test);
       -cos(q2_test)*sin(q1_test);
        cos(q1_test)*cos(q2_test)
    ];

    r23_test = r23_test / norm(r23_test);

    cos_test = dot(r23_test, u_test);
    cos_test = max(-1, min(1, cos_test));

    error_test = acos(cos_test) * 180/pi;
    limit_case_error(case_idx) = error_test;

    fprintf('  Caso %d: u = [%+.0f, %+.0f, %+.0f]^T\n', ...
        case_idx, u_test(1), u_test(2), u_test(3));

    if singular_test
        fprintf('    Singularidad detectada: Sí\n');
    else
        fprintf('    Singularidad detectada: No\n');
    end

    fprintf('    q1 adoptado:         %+.1f°\n', rad2deg(q1_test));
    fprintf('    q2 sin restricción:  %+.1f°\n', rad2deg(q2_test_raw));
    fprintf('    q2 comandado:        %+.1f°\n', rad2deg(q2_test));
    fprintf('    Error tras límite:   %.6f°\n\n', error_test);
end

%% ===== REQUISITO f): GRABAR VÍDEO CON ROTACIÓN DINÁMICA =====
fprintf('f) GRABAR VÍDEO CON ROTACIÓN DINÁMICA\n');
fprintf('─────────────────────────────────────────────────────────────────\n\n');

fig = figure( ...
    'Name', 'Simulación SOFIA - CON ROTACIÓN', ...
    'NumberTitle', 'off', ...
    'Position', [100 100 1200 800]);

ax_main = subplot(1,2,1, 'Parent', fig);
hold(ax_main, 'on');
grid(ax_main, 'on');
axis(ax_main, 'equal');
view(ax_main, 3);
xlabel(ax_main, 'X (m)');
ylabel(ax_main, 'Y (m)');
zlabel(ax_main, 'Z (m)');
title(ax_main, ...
    'Complete module (16 hexagons rotating)', ...
    'FontSize', 12, ...
    'FontWeight', 'bold');

set(ax_main, ...
    'XLim', [-0.4 0.4], ...
    'YLim', [-0.4 0.4], ...
    'ZLim', [-0.1 0.5]);

ax_zoom = subplot(1,2,2, 'Parent', fig);
hold(ax_zoom, 'on');
grid(ax_zoom, 'on');
axis(ax_zoom, 'equal');
view(ax_zoom, 3);
xlabel(ax_zoom, 'X (m)');
ylabel(ax_zoom, 'Y (m)');
zlabel(ax_zoom, 'Z (m)');
title(ax_zoom, ...
    'Zoom: Module 1 (rotation q1, q2)', ...
    'FontSize', 12, ...
    'FontWeight', 'bold');

set(ax_zoom, ...
    'XLim', [-0.3 0.1], ...
    'YLim', [-0.2 0.2], ...
    'ZLim', [-0.1 0.5]);

% Configurar vídeo
video_filename = fullfile(pwd, 'Simulacion_SOFIA_Panal_ConRotacion.mp4');

v = VideoWriter(video_filename, 'MPEG-4');
v.FrameRate = 10;
v.Quality = 90;
open(v);

fprintf('Grabando vídeo: %s\n', video_filename);
fprintf('Procesando frames con ROTACIÓN DINÁMICA:\n\n');

% PARÁMETROS DE VISUALIZACIÓN
colors = parula(params.num_hexagons);
hex_radius = 0.06;
hex_height_vis = 0.02;
n_sides = 6;

% Capturas exactamente en 6, 12, 18 y 24 s
capture_times = [6 12 18 24];
capture_frames = round(capture_times / dt) + 1;

progress_step = max(1, round(n_frames / 10));

%% ===== ANIMACIÓN PRINCIPAL =====
for frame = 1:n_frames

    % Limpiar ejes
    cla(ax_main);
    cla(ax_zoom);

    hold(ax_main, 'on');
    hold(ax_zoom, 'on');

    time = t(frame);
    angle_p = omega_p * time;

    target_x = center_x_p + radius_p * cos(angle_p);
    target_y = center_y_p + radius_p * sin(angle_p);

    % ===== DIBUJAR HEXÁGONOS ROTADOS =====
    for i = 1:params.num_hexagons

        % Ángulos de rotación en este frame
        q1 = q1_traj(i, frame);  % rotación eje X
        q2 = q2_traj(i, frame);  % rotación eje Y

        % Posición base del hexágono
        hex_pos = hex_positions(i, :);

        % Crear cilindro hexagonal
        angles_hex = linspace(0, 2*pi, n_sides+1);

        x_base_local = hex_radius * cos(angles_hex);
        y_base_local = hex_radius * sin(angles_hex);
        z_base_local = zeros(size(angles_hex));

        z_top_local = hex_height_vis * ones(size(angles_hex));
        x_top_local = x_base_local;
        y_top_local = y_base_local;

        % ===== APLICAR ROTACIONES q1 (X) y q2 (Y) =====
        % Matriz de rotación del modelo:
        % R = Rx(q1) * Ry(q2)

        Rx = [
            1 0 0;
            0 cos(q1) -sin(q1);
            0 sin(q1)  cos(q1)
        ];

        Ry = [
             cos(q2) 0 sin(q2);
             0       1 0;
            -sin(q2) 0 cos(q2)
        ];

        R = Rx * Ry;

        % Rotar base inferior
        base_lower = [
            x_base_local;
            y_base_local;
            z_base_local
        ];

        base_lower_rot = R * base_lower;

        x_base = base_lower_rot(1,:) + hex_pos(1);
        y_base = base_lower_rot(2,:) + hex_pos(2);
        z_base = base_lower_rot(3,:) + hex_pos(3);

        % Rotar base superior
        base_upper = [
            x_top_local;
            y_top_local;
            z_top_local
        ];

        base_upper_rot = R * base_upper;

        x_top = base_upper_rot(1,:) + hex_pos(1);
        y_top = base_upper_rot(2,:) + hex_pos(2);
        z_top = base_upper_rot(3,:) + hex_pos(3);

        % Dibujar cilindro hexagonal rotado
        for j = 1:n_sides

            X = [x_base(j) x_base(j+1) x_top(j+1) x_top(j)];
            Y = [y_base(j) y_base(j+1) y_top(j+1) y_top(j)];
            Z = [z_base(j) z_base(j+1) z_top(j+1) z_top(j)];

            patch(ax_main, X, Y, Z, colors(i,:), ...
                'FaceAlpha', 0.7, ...
                'EdgeColor', 'black', ...
                'LineWidth', 0.5);

            if i == 1
                patch(ax_zoom, X, Y, Z, colors(i,:), ...
                    'FaceAlpha', 0.7, ...
                    'EdgeColor', 'black', ...
                    'LineWidth', 0.5);
            end
        end

        % Etiqueta
        text(ax_main, ...
            hex_pos(1), ...
            hex_pos(2), ...
            hex_pos(3) + 0.04, ...
            sprintf('H%d', i), ...
            'HorizontalAlignment', 'center', ...
            'FontSize', 8, ...
            'FontWeight', 'bold');

        if i == 1
            text(ax_zoom, ...
                hex_pos(1), ...
                hex_pos(2), ...
                hex_pos(3) + 0.04, ...
                sprintf('H%d', i), ...
                'HorizontalAlignment', 'center', ...
                'FontSize', 10, ...
                'FontWeight', 'bold');
        end
    end

    % Punto objetivo
    plot3(ax_main, ...
        target_x, target_y, height_p, ...
        'r*', ...
        'MarkerSize', 20);

    plot3(ax_zoom, ...
        target_x, target_y, height_p, ...
        'r*', ...
        'MarkerSize', 20);

    plot3(ax_zoom, ...
        [hex_positions(1,1) target_x], ...
        [hex_positions(1,2) target_y], ...
        [hex_positions(1,3) height_p], ...
        'g-', ...
        'LineWidth', 2);

    % Información
    q1_mean = mean(q1_traj(:, frame)) * 180/pi;
    q2_mean = mean(q2_traj(:, frame)) * 180/pi;

    text(ax_main, ...
        -0.35, -0.35, 0.48, ...
        sprintf('Tiempo: %.1f s\nq₁ prom: %.1f°  q₂ prom: %.1f°', ...
        time, q1_mean, q2_mean), ...
        'FontSize', 10, ...
        'BackgroundColor', 'white', ...
        'EdgeColor', 'black');

    q1_mod1 = q1_traj(1, frame) * 180/pi;
    q2_mod1 = q2_traj(1, frame) * 180/pi;

    text(ax_zoom, ...
        -0.25, -0.15, 0.48, ...
        sprintf('Módulo 1\nq₁: %.1f°  q₂: %.1f°', ...
        q1_mod1, q2_mod1), ...
        'FontSize', 9, ...
        'BackgroundColor', 'white', ...
        'EdgeColor', 'black');

    % Configurar vista
    set(ax_main, ...
        'XLim', [-0.4 0.4], ...
        'YLim', [-0.4 0.4], ...
        'ZLim', [-0.1 0.5]);

    set(ax_zoom, ...
        'XLim', [-0.3 0.1], ...
        'YLim', [-0.2 0.2], ...
        'ZLim', [-0.1 0.5]);

    view(ax_main, 3);
    view(ax_zoom, 3);

    grid(ax_main, 'on');
    grid(ax_zoom, 'on');

    drawnow;

    % Grabar frame del vídeo antes de modificar fondos para PNG
    frame_img = getframe(fig);
    writeVideo(v, frame_img);

    % ===== GUARDAR CAPTURAS LIMPIAS =====
    % Exactamente en t = 6, 12, 18 y 24 s
    if ismember(frame, capture_frames)

        capture_index = find(capture_frames == frame, 1);
        filename = sprintf('s%d.png', capture_index);

        % Fondo transparente en figura y ejes
        set(fig, 'Color', 'none');
        set(ax_main, 'Color', 'none');
        set(ax_zoom, 'Color', 'none');

        exportgraphics(fig, filename, ...
            'BackgroundColor', 'none', ...
            'ContentType', 'image');

        fprintf('✓ Captura guardada: %s en t = %.1f s\n', ...
            filename, time);

        % Restaurar fondo para continuar el vídeo
        set(fig, 'Color', 'white');
        set(ax_main, 'Color', 'white');
        set(ax_zoom, 'Color', 'white');
    end

    if mod(frame, progress_step) == 0 || frame == n_frames
        fprintf('  %.0f%% completado\n', 100 * frame / n_frames);
    end
end

close(v);

fprintf('\n✓ Vídeo guardado: %s\n\n', video_filename);

%% ===== RESUMEN FINAL =====
fprintf('\n╔════════════════════════════════════════════════════════════════╗\n');
fprintf('║              SIMULACIÓN COMPLETADA EXITOSAMENTE               ║\n');
fprintf('╚════════════════════════════════════════════════════════════════╝\n\n');

fprintf('RESUMEN:\n');
fprintf('✓ a) Arreglo de 16 módulos en panal\n');
fprintf('✓ b) Trayectoria circular p(t)\n');
fprintf('✓ c) Cinemática inversa: q₁, q₂ calculados\n');
fprintf('✓ d) Restricción física: ±45°\n');
fprintf('✓ e) Dirección verificada mediante error angular e_theta\n');
fprintf('✓ f) Vídeo grabado con rotación dinámica\n');
fprintf('✓ g) Saturaciones y singularidades registradas\n');
fprintf('✓ h) Casos límite de singularidad evaluados\n\n');

fprintf('RESULTADOS CLAVE:\n');
fprintf('  • Error angular promedio:   %.9f°\n', mean_error);
fprintf('  • Error angular máximo:     %.9f°\n', max_error_value);
fprintf('  • Saturaciones nominales:   %d / %d estados (%.3f %%)\n', ...
    num_sat_samples, total_samples, sat_sample_percent);
fprintf('  • Cuadros con saturación:   %d / %d (%.3f %%)\n', ...
    frames_with_sat, n_frames, sat_frame_percent);
fprintf('  • Singularidades nominales: %d estados, %d cuadros\n', ...
    num_singular_samples, frames_with_singularity);
fprintf('  • Rango q1 requerido:       [%.6f°, %.6f°]\n', ...
    min(q1_raw_deg(:)), max(q1_raw_deg(:)));
fprintf('  • Rango q2 requerido:       [%.6f°, %.6f°]\n\n', ...
    min(q2_raw_deg(:)), max(q2_raw_deg(:)));

fprintf('CASOS LÍMITE:\n');
fprintf('  • u = [+1, 0, 0]^T -> error tras límite: %.6f°\n', ...
    limit_case_error(1));
fprintf('  • u = [-1, 0, 0]^T -> error tras límite: %.6f°\n\n', ...
    limit_case_error(2));

fprintf('ARCHIVOS GENERADOS:\n');
fprintf('  • %s\n', video_filename);
fprintf('  • s1.png  (t = 6 s)\n');
fprintf('  • s2.png  (t = 12 s)\n');
fprintf('  • s3.png  (t = 18 s)\n');
fprintf('  • s4.png  (t = 24 s)\n');
fprintf('  • angular_error_microtest.png\n');
fprintf('  • microtest_metrics.csv\n\n');
