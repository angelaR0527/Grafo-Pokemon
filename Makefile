CXX      := g++
CXXFLAGS := -std=c++17 -O2 -Wall -Wextra -Wpedantic
TARGET   := grafo_pokemon

SRCS     := src_cpp/main.cpp src_cpp/GrafoPokemon.cpp
OBJS     := $(SRCS:.cpp=.o)
DEPS     := $(OBJS:.o=.d)

.PHONY: all run clean

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CXX) $(CXXFLAGS) -o $@ $^

%.o: %.cpp
	$(CXX) $(CXXFLAGS) -MMD -MP -c $< -o $@

# make run ejecuta la lista fija de consultas (resultados reproducibles)
run: $(TARGET)
	./$(TARGET) entrada.txt

clean:
	rm -f $(OBJS) $(DEPS) $(TARGET)

-include $(DEPS)