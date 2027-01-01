#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float phase;
    vec4 tint;
};
void main() {
    vec2 uv = qt_TexCoord0;
    float tide = sin(uv.x * 5. + phase) * 0.15 + 0.65;
    float glow = exp(-6.0 * abs(uv.y - tide)) * smoothstep(0.,0.5,uv.x);
    fragColor = tint * glow * 0.32 * qt_Opacity;
}
