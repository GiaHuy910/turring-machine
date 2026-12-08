#code này nhận vào chuỗi và tạo thành bank cho nó
BLANK = '_'  

class Tape:
    #khởi tạo ô từ chuỗi đầu vào để tạo tape  
    def __init__(self, word: str = ""):    
        self.cell = list(word) if word else [BLANK]
        self.head = 0  
    #đọc ký tự: đọc ở head rồi trả về ký tự tại ô head
    
    def read(self) -> str:    
        if 0 <= self.head < len(self.cell):  
            return self.cell[self.head]  
        return BLANK  #ngoài phạm vi thì trả về blank
    
    #ghi ký tự sembol vào ô head
    #sembol là ký tự cần ghi
    #không trả về gì
    def write(self, sembol: str): 
        if len(sembol) !=1:
            raise ValueError("Lỗi: có nhiều hơn một ký tự ghi.")  
        if 0 <= self.head < len(self.cell):  
            self.cell[self.head] = sembol  
            
    # Thấy R gọi hàm này để đi qua phải
    def right(self):   
        self.head += 1  
        if self.head >= len(self.cell):  #nếu đi hết chuỗi đầu vào thì đi tiếp nữa là blank
            self.cell.append(BLANK) #thêm vô blank
            
    # Gọi khi gặp L để đi qua trái 
    def left(self):   
        self.head -= 1  
        if self.head < 0:  
            self.cell.insert(0, BLANK) #đi hết bên trái thì chèn vào đầu danh sách blank
            self.head = 0 
    
    #di chuyển trên băng:
    def move(self, direction):
        if direction == "L":
            self.left()
        elif direction == "R":
            self.right()
        elif direction == "S":
            pass
        else:
            raise ValueError("Sai ký tự điều hướng, cần L(Left), R(Right) hoặc S(Stay).")
        
    #Cung cấp trạng thái hiện tại của Tape  
    def shot(self):
        return {
            "cells":self.cell.copy(),
            "head":self.head,
            "sembol":self.read()
        }
        
    #hiển thị băng
    #đầu vào là số ô tối đa muốn hiển thị
    #đầu ra là cửa số băng, căn giữa head, ô đang ở head có dấu []
    
    #CHỈ DÙNG HÀM DISPLAY() ĐỂ DEBUG NẾU CÓ LỖI CẦN XEM Ở HEAD COI BĂNG CHẠY TỚI ĐÂU RỒI
    #KHÔNG DÙNG VÀO GIAO DIỆN 
    def display(self, width=50) -> str:  
        start = max(0, self.head - width// 2)  #chia lấy phần nghuyên để lùi về giữa băng lấy số lớn
        end = min(len(self.cell), start + width)  # 
        parts = []  
        for i in range(start, end):  
            if i == self.head:  
                parts.append(f"[{self.cell[i]}]")  
            else:  
                parts.append(str(self.cell[i]))  
        return "".join(parts) 
    
    #lấy nội dung băng ở hiện tại và thể hiện dưới dạng chuỗi để xem từng bước.
    def content(self) -> str:    
        content = ''.join(self.cell).rstrip(BLANK)  
        return content  
#chạy test thử
def main():
    bang = Tape("1001")
    print(bang.read())
    bang.write("X")
    print(bang.display())
    bang.move("R")
    print(bang.display())
    bang.move("R")
    print(bang.display())
    bang.move("L")
    print(bang.display())
    bang.move("S")
    print(bang.display())
if __name__ == "__main__":
        main()