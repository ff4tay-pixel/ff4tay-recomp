// Draws pictures of 432x240 with the light and weather of the engine (add_areas in gx_tev.c), without the game. See preview.py.
// Usage: preview <fragment shader> <out folder> <width> <height>, and a line for each picture on the standard input:
// name, picture (raw RGB, 432x240), area, and its four values.
#define GL_GLEXT_PROTOTYPES
#include <GLFW/glfw3.h>
#include <GL/glext.h>
#include <stdio.h>
#include <stdlib.h>

#define GL(type, name) type name = (type)glfwGetProcAddress(#name)

static char *whole(const char *path) {
  FILE *f = fopen(path, "rb");
  if (!f) exit(2);
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  rewind(f);
  char *text = calloc(1, (size_t)n + 1);
  fread(text, 1, (size_t)n, f);
  fclose(f);
  return text;
}

int main(int argc, char **argv) {
  if (argc != 5 || !glfwInit()) return 2;
  int w = atoi(argv[3]), h = atoi(argv[4]);
  glfwWindowHint(GLFW_VISIBLE, 0);
  glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
  glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
  GLFWwindow *window = glfwCreateWindow(64, 64, "preview", 0, 0);
  if (!window) return 3;
  glfwMakeContextCurrent(window);
  GL(PFNGLCREATESHADERPROC, glCreateShader); GL(PFNGLSHADERSOURCEPROC, glShaderSource); GL(PFNGLCOMPILESHADERPROC, glCompileShader);
  GL(PFNGLGETSHADERIVPROC, glGetShaderiv); GL(PFNGLGETSHADERINFOLOGPROC, glGetShaderInfoLog); GL(PFNGLCREATEPROGRAMPROC, glCreateProgram);
  GL(PFNGLATTACHSHADERPROC, glAttachShader); GL(PFNGLLINKPROGRAMPROC, glLinkProgram); GL(PFNGLUSEPROGRAMPROC, glUseProgram);
  GL(PFNGLGETUNIFORMLOCATIONPROC, glGetUniformLocation); GL(PFNGLUNIFORM4FPROC, glUniform4f); GL(PFNGLUNIFORM1IPROC, glUniform1i);
  GL(PFNGLUNIFORM2FPROC, glUniform2f); GL(PFNGLGENVERTEXARRAYSPROC, glGenVertexArrays); GL(PFNGLBINDVERTEXARRAYPROC, glBindVertexArray);
  GL(PFNGLGENFRAMEBUFFERSPROC, glGenFramebuffers); GL(PFNGLBINDFRAMEBUFFERPROC, glBindFramebuffer);
  GL(PFNGLFRAMEBUFFERTEXTURE2DPROC, glFramebufferTexture2D);
  const char *texts[] = {"#version 330 core\nvoid main() { gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0); }\n", whole(argv[1])};
  GLuint program = glCreateProgram(), array, targets[2], buffer;
  for (int i = 0; i < 2; i++) {
    GLuint shader = glCreateShader(i ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER);
    glShaderSource(shader, 1, &texts[i], 0);
    glCompileShader(shader);
    GLint good;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &good);
    if (!good) {
      char log[4000];
      glGetShaderInfoLog(shader, sizeof log, 0, log);
      fprintf(stderr, "%s\n", log);
      return 4;
    }
    glAttachShader(program, shader);
  }
  glLinkProgram(program);
  glUseProgram(program);
  glGenVertexArrays(1, &array);
  glBindVertexArray(array);
  glGenTextures(2, targets);
  glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
  glPixelStorei(GL_PACK_ALIGNMENT, 1);
  glBindTexture(GL_TEXTURE_2D, targets[0]);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, 0);
  glGenFramebuffers(1, &buffer);
  glBindFramebuffer(GL_FRAMEBUFFER, buffer);
  glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, targets[0], 0);
  glBindTexture(GL_TEXTURE_2D, targets[1]);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  glViewport(0, 0, w, h);
  glUniform2f(glGetUniformLocation(program, "screen"), (float)w, (float)h);
  char name[200], picture[600], path[900];
  int area;
  float v[4];
  unsigned char *out = malloc((size_t)w * h * 3);
  while (scanf("%199s %599s %d %f %f %f %f", name, picture, &area, v, v + 1, v + 2, v + 3) == 7) {
    char *pixels = whole(picture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB8, 432, 240, 0, GL_RGB, GL_UNSIGNED_BYTE, pixels);
    free(pixels);
    glUniform4f(glGetUniformLocation(program, "area"), v[0], v[1], v[2], v[3]);
    glUniform1i(glGetUniformLocation(program, "kind"), area);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE, out);
    snprintf(path, sizeof path, "%s/%s.rgb", argv[2], name);
    FILE *f = fopen(path, "wb");
    fwrite(out, 3, (size_t)w * h, f);
    fclose(f);
  }
  return glGetError() ? 5 : 0;
}
